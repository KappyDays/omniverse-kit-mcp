/* Native-tool acceptance runner. Evaluate this file to obtain the async runner.
 * No network/client/process creation: invoke(name,args) must call the selected
 * workspace's existing MCP tools. Three checkpoints preserve visual review.
 */
(function () {
    "use strict";
    const fail = (condition, message) => { if (!condition) throw new Error(message); };
    function unwrap(raw) {
        if (typeof raw === "string") return unwrap(JSON.parse(raw));
        fail(raw && !raw.isError, "MCP transport reported an error");
        if (Array.isArray(raw.content)) {
            const texts = raw.content.filter(x => x.type === "text");
            fail(texts.length === 1, "Expected one JSON MCP text response");
            return unwrap(texts[0].text);
        }
        fail(raw.ok === true && (!raw.status || raw.status === "passed"),
            [raw.error_code, raw.message].filter(Boolean).join(": ") || "Tool did not report success");
        return raw.data === undefined ? raw : raw.data;
    }
    function widgetMap(tree, title, assembly) {
        fail(tree.matched_windows.length === 1 && tree.matched_windows[0] === title,
            "Expected one visible workbench window");
        const widgets = tree.widgets.filter(w => w.visible && w.enabled);
        const fields = (type, count) => {
            const values = widgets.filter(w => w.type === type).sort((a,b) => a.path.localeCompare(b.path));
            fail(values.length === count, `UI contract changed: ${type} count`);
            return values.map(w => w.path);
        };
        const buttons = {};
        const noun = assembly ? "assembly" : "layout";
        for (const label of [`Build ${noun}`, "Cancel build", `Frame ${noun}`, "Recover controls", `Cleanup ${noun}`, `Save ${noun} USD`,
                             ...(assembly ? ["Load recipe"] : [])]) {
            const matches = widgets.filter(w => w.type === "Button" && w.label === label);
            fail(matches.length === 1, `UI contract changed: ${label}`);
            buttons[label] = matches[0].path;
        }
        return {buttons, strings: fields("StringField",assembly ? 4 : 3), integers: fields("IntField",2),
            floats: fields("FloatField",6), checks: fields("CheckBox",2)};
    }
    function reviewMatches(review, capture) {
        fail(review && review.accepted === true && review.sha256 === capture.sha256 &&
            typeof review.finding === "string" && review.finding.trim().length > 0,
            "Inspect the checkpoint image and provide its matching SHA-256 and finding");
    }
    return async function runAssetLayoutAcceptance(invoke, request, hooks = {}) {
        const now = hooks.now || Date.now;
        const sleep = hooks.sleep || (ms => new Promise(resolve => setTimeout(resolve, ms)));
        const state = request.state ? JSON.parse(JSON.stringify(request.state)) : {
            schema_version: 1, options: request.options, journal: [], tool_calls: 0,
            checkpoint: "new", prepared: false, cleanup: null,
        };
        const o = state.options;
        fail(o && (o.workflow === undefined || ["layout","assembly"].includes(o.workflow)), "Unknown workflow");
        const assembly = o.workflow === "assembly";
        const noun = assembly ? "assembly" : "layout";
        const target = o?.target;
        if (target !== undefined) {
            fail(target && /^omni\.mycompany\.[a-z][a-z0-9_]{2,47}$/.test(target.extension_id) &&
                target.extension_id !== "omni.mycompany.asset_layout", "Expected a generated extension identity");
            fail(typeof target.window_title === "string" && /^[\x20-\x7e]{3,80}$/.test(target.window_title) &&
                target.window_title.trim() === target.window_title && !/[\\/]/.test(target.window_title) &&
                target.window_title.toLowerCase() !== "asset layout workbench", "Expected a distinct generated window title");
            fail(["config","defaults","workflow","__init__"].every(k => /^[a-fA-F0-9]{64}$/.test(o.source_hashes?.[k])),
                "Generated targets require config, defaults, workflow and __init__ source hashes");
        }
        const EXT = target?.extension_id || "omni.mycompany.asset_layout";
        const TITLE = target?.window_title || "Asset Layout Workbench";
        fail(o && /^[a-f0-9]{16,32}$/.test(o.token), "A unique hexadecimal run token is required");
        fail(["isaac-sim","usd-composer"].includes(o.app_profile), "Select the expected app profile");
        if (assembly) {
            fail(target && /^[a-fA-F0-9]{64}$/.test(o.source_hashes?.assembly) &&
                /^[a-fA-F0-9]{64}$/.test(o.assembly_probe_sha256) && typeof o.assembly_probe_path === "string",
                "Assembly target, source and probe hashes are required");
            fail(Array.isArray(o.catalog_evidence) && o.catalog_evidence.length > 0 &&
                o.catalog_evidence.every(e => e && /^https:\/\//.test(e.url) && e.source),
                "Record catalog evidence for every assembly asset");
        } else if (o.source_kind === "authored") {
            fail(target && o.authored_evidence?.path === o.asset_url && o.authored_evidence.source &&
                /^[a-fA-F0-9]{64}$/.test(o.authored_evidence.sha256) &&
                Array.isArray(o.authored_evidence.dependencies) &&
                o.authored_evidence.dependencies.every(e => e.path && /^[a-fA-F0-9]{64}$/.test(e.sha256)),
                "Record authored source provenance, root hash and local dependency hashes");
        } else {
            fail(o.source_kind === undefined || o.source_kind === "catalog", "Unknown source kind");
            fail(typeof o.asset_url === "string" && /^https:\/\//.test(o.asset_url), "Catalog HTTPS asset URL required");
            fail(o.catalog_evidence && o.catalog_evidence.url === o.asset_url && o.catalog_evidence.source,
                "Record the fresh catalog discovery source and exact URL");
        }
        fail(o.source_hashes && ["layout","runtime","extension"].every(k => /^[a-fA-F0-9]{64}$/.test(o.source_hashes[k])),
            "Expected extension source hashes are required");
        fail(/^[a-fA-F0-9]{64}$/.test(o.probe_sha256), "Expected probe source hash required");
        const deadline = now() + 420000;
        let current = "preflight", cleanupMode = false;
        const call = async (id, name, args) => {
            current = id;
            fail(cleanupMode || now() < deadline, "Acceptance phase deadline exceeded");
            const start = now();
            state.tool_calls += 1;
            try {
                const data = unwrap(await invoke(name,args));
                state.journal.push({id, tool:name, status:"passed", duration_ms:now()-start});
                return data;
            } catch (error) {
                state.journal.push({id, tool:name, status:"failed", message:String(error.message), duration_ms:now()-start});
                throw error;
            }
        };
        const probe = async (command, value = null) => {
            const moduleName = "_asset_layout_acceptance_" + o.token;
            const argument = JSON.stringify(JSON.stringify(value));
            const bootstrap = command === "prepare" ? `
import importlib.util, pathlib, hashlib
_source = pathlib.Path(${JSON.stringify(o.probe_path)})
assert hashlib.sha256(_source.read_bytes()).hexdigest() == ${JSON.stringify(o.probe_sha256.toLowerCase())}, 'Probe source changed'
assert ${JSON.stringify(moduleName)} not in sys.modules, 'Run token already used'
_spec = importlib.util.spec_from_file_location(${JSON.stringify(moduleName)}, _source)
_module = importlib.util.module_from_spec(_spec)
sys.modules[${JSON.stringify(moduleName)}] = _module
_spec.loader.exec_module(_module)
${assembly ? `
_assembly_source = pathlib.Path(${JSON.stringify(o.assembly_probe_path)})
assert hashlib.sha256(_assembly_source.read_bytes()).hexdigest() == ${JSON.stringify(o.assembly_probe_sha256?.toLowerCase())}, 'Assembly probe source changed'
_assembly_spec = importlib.util.spec_from_file_location(${JSON.stringify(moduleName + "_assembly")}, _assembly_source)
_assembly_module = importlib.util.module_from_spec(_assembly_spec)
sys.modules[${JSON.stringify(moduleName + "_assembly")}] = _assembly_module
_assembly_spec.loader.exec_module(_assembly_module)
_module.probe = _assembly_module.create_probe(_module)
` : "_module.probe = _module.Probe()"}
` : "";
            const code = `import sys, json\n${bootstrap}\n_probe = sys.modules[${JSON.stringify(moduleName)}].probe\nresult = _probe.${command}(${value === null ? "" : `json.loads(${argument})`})`;
            const data = await call(`probe:${command}`, "kit_python_run", {code,return_keys:["result"]});
            fail(data.ok === true && data.returned && data.returned.result !== undefined,
                "Python bridge returned no successful probe result");
            return data.returned.result;
        };
        const closeCapture = async () => {
            const result = await call("close_log_capture", "extension_capture_logs", {stop_after_capture:true});
            fail(result.capture_stop_requested === true && result.capture_stop_completed === true &&
                result.capture_stop_timed_out === false && result.capture_running === false,
                "Carb log hook did not close; refusing asset load");
        };
        const tree = async () => {
            await call("show_workbench", "window_ui_show", {name:TITLE,focus:true,settle_frames:10});
            state.widgets = widgetMap(await call("read_ui_contract", "extension_get_ui_tree", {window:TITLE}), TITLE, assembly);
        };
        const ui = async (path, action, text) => {
            await probe("guard");
            return call(`ui:${action}`, "extension_ui_invoke", {
                widget_path:path, action, ...(text === undefined ? {} : {text:String(text)})});
        };
        const button = label => ui(state.widgets.buttons[label], "click");
        const configure = async config => {
            if (assembly) {
                const recipe = await probe("write_recipe", config);
                await ui(state.widgets.strings[0], "type", recipe.path);
                await button("Load recipe");
                await probe("check_recipe", config);
                return;
            }
            await ui(state.widgets.strings[0], "type", o.asset_url);
            await ui(state.widgets.integers[0], "type", config.rows);
            await ui(state.widgets.integers[1], "type", config.columns);
            const values = [config.gap_x_m,config.gap_y_m,config.yaw_deg,config.origin_x_m,config.origin_y_m,config.ground_z_m];
            for (let i=0;i<values.length;i++) await ui(state.widgets.floats[i],"type",values[i]);
            await ui(state.widgets.checks[0], config.source_kind === "authored" ? "check" : "uncheck");
            await ui(state.widgets.checks[1], config.preview_light ? "check" : "uncheck");
        };
        const wait = async (command, ready, timeout=190000) => {
            const stop = now()+timeout;
            for (let count=0;count<200;count++) {
                const value = await probe(command);
                fail(!value.error, value.error || "Build failed");
                if (ready(value)) return value;
                fail(now()<stop, `Timed out waiting for ${command}`);
                await sleep(1000);
            }
            throw new Error(`Poll limit exceeded: ${command}`);
        };
        const capture = async name => {
            await probe("guard");
            const result = await call(`capture:${name}`, "viewport_capture", {
                output_path:o.output_dir.replace(/\\/g,"/")+"/"+name+".png", overwrite:false,
                width:1280,height:720,return_stats:true,warmup_frames:30});
            fail(result.warmup_frames_used >= 30, "Capture did not honor the requested warmup frames");
            fail(result.path && result.sha256 && result.pixel_variance &&
                result.pixel_variance.some(v => Number.isFinite(v) && v > 1), "Blank or unmeasured capture");
            return result;
        };
        let config = state.layout_config || {asset_url:o.asset_url,rows:2,columns:3,gap_x_m:.7,gap_y_m:1.1,
            yaw_deg:25,origin_x_m:0,origin_y_m:0,ground_z_m:.2,preview_light:true};
        const saveReport = async () => {
            if (state.prepared) state.report_path = (await probe("record",state)).path;
        };
        try {
            const runtime = await call("runtime_freshness", "mcp_runtime_info", {});
            fail(runtime.app_profile === o.app_profile && runtime.tool_profile === "full" &&
                runtime.source_newer_than_import === false && runtime.restart_required_for_latest_mcp_code === false,
                "Wrong app profile or stale/incomplete MCP host");
            state.runtime = runtime;
            if (request.phase === "prepare") {
                fail(state.checkpoint === "new", "Prepare is single-use");
                // Mark the bootstrap attempt so partial preparation gets cleanup.
                state.prepared = true;
                state.stage = await probe("prepare", o);
                await call("activate_workbench", "extension_activate", {ext_id:EXT,reload:false});
                await call("activate_ui_test", "extension_activate", {ext_id:"omni.kit.ui_test",reload:false});
                state.freshness = await probe("freshness");
                if (target) {
                    config = state.freshness.startup_config;
                    if (assembly) {
                        fail(config && Array.isArray(config.groups) && config.groups.length > 0,
                            "Generated assembly defaults are missing");
                        const urls = [...new Set(config.groups.map(g => g.layout.asset_url))].sort();
                        fail(JSON.stringify(urls) === JSON.stringify([...new Set(o.catalog_evidence.map(e => e.url))].sort()),
                            "Assembly defaults must match the discovered assets");
                    } else fail(config && config.asset_url === o.asset_url &&
                        (config.source_kind || "catalog") === (o.source_kind || "catalog"),
                        "Generated defaults must match the selected source and kind");
                }
                state.layout_config = config;
                await tree();
                const representative = assembly ? {...config,groups:config.groups.map(g => ({...g,
                    layout:{...g.layout,rows:1,columns:1,yaw_deg:0,ground_z_m:0}}))} :
                    {...config,rows:1,columns:1,yaw_deg:0,ground_z_m:0};
                await configure(representative);
                await closeCapture();
                await button(`Build ${noun}`);
                await wait("status", r => !r.busy && r.count === (assembly ? config.groups.length : 1) && (!assembly || r.ready));
                state.representative = await probe("measure", representative);
                await button(`Frame ${noun}`);
                state.representative_capture = await capture("representative");
                state.checkpoint = "representative_visual_review";
            } else if (request.phase === "execute") {
                fail(state.checkpoint === "representative_visual_review", "Prepare and inspect the representative first");
                reviewMatches(request.review,state.representative_capture);
                state.representative_review = request.review;
                await probe("guard");
                await button(`Cleanup ${noun}`);
                state.first_cleanup = await probe("check_cleanup");
                await configure(config);
                await closeCapture();
                await button(`Build ${noun}`);
                const expectedCount = assembly ? config.groups.reduce((n,g) => n+g.layout.rows*g.layout.columns,0) : config.rows*config.columns;
                await wait("status", r => !r.busy && r.count === expectedCount && (!assembly || r.ready));
                state.layout = await probe("measure",config);
                await button(`Frame ${noun}`);
                state.layout_capture = await capture("layout");
                await ui(state.widgets.strings[assembly ? 3 : 1],"type",o.output_dir.replace(/\\/g,"/")+"/exports");
                await button(`Save ${noun} USD`);
                state.export_first = await probe("check_export");
                await button(`Save ${noun} USD`);
                state.export_second = await probe("check_export");
                await probe("guard");
                await call("reload_workbench", "extension_reload", {ext_id:EXT});
                await tree();
                state.reload_freshness = await probe("freshness");
                await button("Recover controls");
                state.recovered = await probe("measure",config);
                await button(`Cleanup ${noun}`);
                state.second_cleanup = await probe("check_cleanup");
                await closeCapture();
                state.reopen = await probe("reopen");
                // At least ten Kit updates before consulting streaming/bounds.
                await call("reopen_settle", "window_ui_show", {name:TITLE,focus:false,settle_frames:10});
                state.reopened = await wait("check_reopen", r => r.ready);
                await call("frame_reopened", "viewport_frame_prims", {prim_paths:state.reopened.paths,margin:.15});
                state.reopened_capture = await capture("reopened");
                state.checkpoint = "final_visual_review";
            } else if (request.phase === "finish") {
                fail(state.checkpoint === "final_visual_review", "Execute and inspect final images first");
                reviewMatches(request.review?.layout,state.layout_capture);
                reviewMatches(request.review?.reopened,state.reopened_capture);
                state.final_review = request.review;
                state.cleanup = await probe("cleanup");
                fail(state.cleanup.cleaned && state.cleanup.root_layer_restored &&
                    state.cleanup.camera_poses_restored === true,
                    "Final cleanup did not restore scratch root and camera poses");
                state.checkpoint = "passed";
            } else if (request.phase === "abort") {
                cleanupMode = true;
                await button("Cancel build");
                await wait("status", r=>!r.busy,30000);
                state.cleanup = await probe("cleanup");
                state.checkpoint = "aborted";
            } else throw new Error("Unknown acceptance phase");
        } catch (error) {
            state.failure = {step:current,message:String(error.message)};
            state.checkpoint = "failed";
            cleanupMode = true;
            if (state.prepared) {
                try {
                    // Never click on a replacement Stage; guard fails closed.
                    if (state.widgets) {
                        await button("Cancel build");
                        await wait("status",r=>!r.busy,30000);
                    }
                } catch (cancelError) { state.cancel_error = String(cancelError.message); }
                try { state.cleanup = await probe("cleanup"); }
                catch (cleanupError) { state.cleanup = {cleaned:false,message:String(cleanupError.message)}; }
            }
        }
        try { await saveReport(); }
        catch (error) {
            state.record_error = String(error.message);
            if (state.checkpoint === "passed") state.checkpoint = "failed";
        }
        return state;
    };
})()
