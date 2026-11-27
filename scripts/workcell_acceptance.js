/* Evaluate to obtain run(invoke, request, hooks). Invoke uses only the selected
 * workspace's native MCP tools. No client, process launch or controller shortcut.
 */
(function () {
    "use strict";
    const fail = (ok, message) => { if (!ok) throw new Error(message); };
    const hash = value => typeof value === "string" && /^[a-f0-9]{64}$/i.test(value);
    function unwrap(raw) {
        if (typeof raw === "string") return unwrap(JSON.parse(raw));
        fail(raw && !raw.isError, "Native MCP transport failed");
        if (Array.isArray(raw.content)) {
            const texts = raw.content.filter(v => v.type === "text");
            fail(texts.length === 1, "Expected one native JSON result");
            return unwrap(texts[0].text);
        }
        fail(raw.ok === true, raw.message || raw.error_code || "Native tool did not succeed");
        return raw.data === undefined ? raw : raw.data;
    }
    function review(review, capture) {
        fail(review?.accepted === true && review.sha256 === capture?.sha256 &&
            typeof review.finding === "string" && review.finding.trim(),
            "Inspect the image and supply its matching hash and finding");
    }
    function widget(tree, type, label) {
        const matches = tree.widgets.filter(w => w.visible && w.enabled && w.type === type && w.label === label);
        fail(matches.length === 1, "Expected one visible " + type + ": " + label);
        return matches[0];
    }
    function equivalent(a, b) {
        if (a === b) return true;
        if (!a || !b || typeof a !== "object" || typeof b !== "object") return false;
        const keys = Object.keys(a);
        return keys.length === Object.keys(b).length && keys.every(k =>
            Object.prototype.hasOwnProperty.call(b, k) && equivalent(a[k], b[k]));
    }
    return async function runWorkcellAcceptance(invoke, request, hooks = {}) {
        const now = hooks.now || Date.now;
        const sleep = hooks.sleep || (ms => new Promise(resolve => setTimeout(resolve, ms)));
        const state = request.state ? JSON.parse(JSON.stringify(request.state)) : {
            schema_version: 1, options: request.options, checkpoint: "new", prepared: false, journal: [],
        };
        const o = state.options;
        fail(o && /^[a-f0-9]{16,32}$/.test(o.token), "Unique hexadecimal run token required");
        fail(hash(o.probe_sha256) && hash(o.base_probe_sha256), "Both probe hashes required");
        fail(o.task && o.configuration && Array.isArray(o.evidence_assertions) && o.evidence_assertions.length,
            "Task configuration and measured assertions required");
        fail(Array.isArray(o.asset_evidence) && o.asset_evidence.length &&
            o.asset_evidence.every(v => typeof v.url === "string" && v.url.startsWith("https://") && v.source),
            "Record real catalog asset provenance before acceptance");
        fail(["catalog", "engine", "scene", "compat", "runtime", "panel", "settling", "setup_file", "extension"]
            .every(k => hash(o.source_hashes?.[k])), "Workcell dependency hashes required");
        if (o.target) {
            fail(/^omni\.mycompany\.[a-z][a-z0-9_]{2,47}$/.test(o.target.extension_id) &&
                o.target.extension_id !== "omni.mycompany.workcell_tasks" &&
                /^[\x20-\x7e]{3,80}$/.test(o.target.window_title) &&
                hash(o.target.source_hashes?.extension) && hash(o.target.source_hashes?.workflow),
                "Invalid generated target identity");
        }
        const title = o.target?.window_title || "Robot Workcell Tasks";
        const ext = o.target?.extension_id || "omni.mycompany.workcell_tasks";
        const deadline = now() + 420000;
        let current = "preflight", recovering = false;
        const call = async (id, name, args) => {
            current = id;
            fail(recovering || now() < deadline, "Acceptance deadline exceeded");
            const started = now();
            try {
                const result = unwrap(await invoke(name, args));
                state.journal.push({id, tool: name, status: "passed", duration_ms: now() - started});
                return result;
            } catch (error) {
                state.journal.push({id, tool: name, status: "failed", message: String(error.message)});
                throw error;
            }
        };
        const probe = async (command, value = null) => {
            const name = "_workcell_acceptance_" + o.token;
            const bootstrap = command === "prepare" ? `
import importlib.util, pathlib, hashlib
assert ${JSON.stringify(name)} not in sys.modules, 'Run token already used'
_base_path = pathlib.Path(${JSON.stringify(o.base_probe_path)})
_path = pathlib.Path(${JSON.stringify(o.probe_path)})
assert hashlib.sha256(_base_path.read_bytes()).hexdigest() == ${JSON.stringify(o.base_probe_sha256.toLowerCase())}, 'Base probe changed'
assert hashlib.sha256(_path.read_bytes()).hexdigest() == ${JSON.stringify(o.probe_sha256.toLowerCase())}, 'Workcell probe changed'
_bs = importlib.util.spec_from_file_location(${JSON.stringify(name + "_base")}, _base_path)
_base = importlib.util.module_from_spec(_bs)
sys.modules[${JSON.stringify(name + "_base")}] = _base
_bs.loader.exec_module(_base)
_spec = importlib.util.spec_from_file_location(${JSON.stringify(name)}, _path)
_module = importlib.util.module_from_spec(_spec)
sys.modules[${JSON.stringify(name)}] = _module
_spec.loader.exec_module(_module)
_module.probe = _module.create_probe(_base)
` : "";
            const argument = value === null ? "" : `json.loads(${JSON.stringify(JSON.stringify(value))})`;
            const code = `import sys, json\n${bootstrap}\nresult = sys.modules[${JSON.stringify(name)}].probe.${command}(${argument})`;
            const result = await call("probe:" + command, "kit_python_run", {code, return_keys: ["result"]});
            fail(result.ok === true && result.returned?.result !== undefined, "Probe execution failed");
            return result.returned.result;
        };
        const tree = async () => {
            await call("show_panel", "window_ui_show", {name: title, focus: true, settle_frames: 10});
            state.tree = await call("read_ui", "extension_get_ui_tree", {window: title});
            fail(state.tree.matched_windows.length === 1 && state.tree.matched_windows[0] === title,
                "Expected one target window");
            return state.tree;
        };
        const ui = async (type, label, action = "click", text, value) => {
            await probe("guard");
            const result = await call("ui:" + label, "extension_ui_invoke", {
                widget_path: widget(state.tree, type, label).path, action,
                ...(text === undefined ? {} : {text: String(text)}),
                ...(value === undefined ? {} : {value}),
            });
            if (action === "type") {
                let matches = result.post_state?.value === String(text);
                if (label === "task_config") {
                    // Kit's multiline editor can append a newline on commit.
                    // Compare the complete JSON value, never a prefix or subset.
                    try { matches = equivalent(JSON.parse(result.post_state.value), JSON.parse(String(text))); }
                    catch (_) { matches = false; }
                }
                fail(matches, "UI text readback differs: " + label);
            }
            return result;
        };
        const button = label => ui("Button", label);
        const section = async (label, buttonLabel) => {
            await tree();
            const path = widget(state.tree, "CollapsableFrame", label).path;
            if ((await probe("section_state", {path})).collapsed) {
                // A CollapsableFrame's center is not its header. The real title
                // label is a native click target, including after a rebuild.
                await ui("Label", label);
                await tree();
            }
            fail((await probe("section_state", {path})).collapsed === false,
                "Settings section did not expand: " + label);
            widget(state.tree, "Button", buttonLabel);
        };
        const wait = async (ready, timeout = 180000) => {
            const stop = now() + timeout;
            for (let count = 0; count < 200; count++) {
                const value = await probe("status");
                fail(!value.error && !["failed", "cancelled"].includes(value.state), value.error || "Task failed");
                if (ready(value)) return value;
                fail(now() < stop, "Timed out observing Workcell operation");
                await sleep(1000);
            }
            throw new Error("Workcell observation limit exceeded");
        };
        const capture = async name => {
            await probe("guard");
            const result = await call("capture:" + name, "viewport_capture", {
                output_path: o.output_dir.replace(/\\/g, "/") + "/" + name + ".png",
                overwrite: false, width: 1280, height: 720, return_stats: true, warmup_frames: 30,
            });
            fail(hash(result.sha256) && result.warmup_frames_used >= 30 &&
                result.pixel_variance?.some(v => Number.isFinite(v) && v > 1), "Unmeasured or blank capture");
            return result;
        };
        const closeLogs = async () => {
            const logs = await call("close_logs", "extension_capture_logs", {stop_after_capture: true});
            fail(logs.capture_stop_requested === true && logs.capture_stop_completed === true &&
                logs.capture_stop_timed_out === false && logs.capture_running === false, "Log hook did not close");
            return logs;
        };
        const cleanup = async () => {
            await probe("guard");
            const before = await probe("status");
            if (before.state === "empty" && !before.busy) {
                state.cleanup = await probe("cleanup");
                fail(state.cleanup.cleaned && state.cleanup.camera_poses_restored,
                    "Camera cleanup failed");
                return;
            }
            await tree();
            await button("Stop Task");
            await call("stop_timeline", "simulation_stop", {});
            // Cancelled is expected here; wait only for the asynchronous handle.
            for (let i = 0; i < 30; i++) {
                const status = await probe("status");
                if (!status.busy) break;
                fail(i < 29, "Cancellation did not settle");
                await sleep(500);
            }
            await button("Cleanup");
            state.cleanup = await probe("cleanup");
            fail(state.cleanup.cleaned && state.cleanup.camera_poses_restored,
                "Owned station or camera cleanup failed");
        };
        try {
            state.runtime = await call("runtime", "mcp_runtime_info", {});
            fail(state.runtime.app_profile === "isaac-sim" && state.runtime.tool_profile === "full" &&
                state.runtime.source_newer_than_import === false &&
                state.runtime.restart_required_for_latest_mcp_code === false, "Wrong or stale native runtime");
            if (request.phase === "prepare") {
                fail(state.checkpoint === "new", "Prepare is single-use");
                const info = await call("target_enabled", "extension_get_info", {ext_id: ext});
                fail(info.info?.enabled === true, "Enable the intended extension before acceptance");
                state.prepared = true;
                state.preparation = await probe("prepare", o);
                await tree();
                await ui("ComboBox", "task_selector", "select", undefined, state.preparation.task_index);
                await ui("StringField", "task_config", "type", JSON.stringify(state.preparation.configuration));
                await section("Task setup", "Save Setup");
                await ui("StringField", "setup_file", "type", state.preparation.setup_path);
                await button("Save Setup");
                await probe("check_setup");
                await button("Load Setup");
                await tree();
                fail(equivalent(JSON.parse(widget(state.tree, "StringField", "task_config").value),
                    state.preparation.configuration), "Loaded UI settings differ");
                await button("Check Setup");
                await tree();
                fail(state.tree.widgets.some(w => w.type === "Label" &&
                    w.label === "Setup checks passed. Snapshot only; Spawn / Bind rechecks."),
                    "Check Setup did not report ready");
                await closeLogs();
                await button("Spawn / Bind");
                state.ready = await wait(v => v.state === "ready" && !v.busy);
                await button("Frame Scene");
                state.ready_capture = await capture("ready");
                state.checkpoint = "ready_visual_review";
            } else if (request.phase === "execute") {
                fail(state.checkpoint === "ready_visual_review", "Prepare and review the station first");
                review(request.review, state.ready_capture);
                await probe("guard");
                await call("play", "simulation_play", {});
                await tree();
                const run = await call("start_and_wait", "extension_ui_run_and_wait", {
                    widget_path: widget(state.tree, "Button", "Start").path, action: "click",
                    wait_prim_path: state.ready.root, wait_property_name: "workcell:state",
                    wait_expected_value: "succeeded", timeout_s: 90, poll_interval_s: .5,
                });
                state.terminal_status = await probe("status");
                fail(run.wait_passed === true && !run.timed_out, state.terminal_status.error || "Task success timed out");
                state.success = await probe("success");
                state.result_capture = await capture("result");
                await section("Export result", "Export Result");
                await ui("StringField", "export_directory", "type", state.preparation.export_directory);
                await button("Export Result");
                state.export = await probe("check_export");
                state.checkpoint = "result_visual_review";
            } else if (request.phase === "finish") {
                fail(state.checkpoint === "result_visual_review", "Execute and review the measured result first");
                review(request.review, state.result_capture);
                await cleanup();
                state.cleanup_capture = await capture("cleanup");
                state.checkpoint = "cleanup_visual_review";
            } else if (request.phase === "acknowledge") {
                fail(state.checkpoint === "cleanup_visual_review", "Finish owned cleanup first");
                review(request.review, state.cleanup_capture);
                state.cleanup = await probe("cleanup");
                state.export = await probe("check_export");
                fail(state.cleanup.cleaned && state.cleanup.camera_poses_restored &&
                    state.export.matches_snapshot, "Final cleanup/export verification failed");
                state.checkpoint = "passed";
            } else if (request.phase === "abort") {
                recovering = true;
                await cleanup();
                state.checkpoint = "aborted";
            } else throw new Error("Unknown acceptance phase");
        } catch (error) {
            state.failure = state.failure || {step: current, message: String(error.message)};
            state.checkpoint = "failed";
            recovering = true;
            if (state.prepared) {
                try { await cleanup(); }
                catch (cleanupError) { state.cleanup = {cleaned: false, message: String(cleanupError.message)}; }
            }
        }
        try { state.logs = await closeLogs(); }
        catch (error) { state.log_error = String(error.message); state.checkpoint = "failed"; }
        if (state.prepared) {
            try { state.report_path = (await probe("record", state)).path; }
            catch (error) { state.record_error = String(error.message); state.checkpoint = "failed"; }
        }
        return state;
    };
})()
