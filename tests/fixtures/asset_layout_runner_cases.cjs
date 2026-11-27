/* Orchestration tests with a deliberately fallible native-tool adapter. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const test = require('node:test');
const source = fs.readFileSync(process.argv[2], 'utf8');
const run = vm.runInNewContext(source, {setTimeout});
const options = {token:'0123456789abcdef',app_profile:'usd-composer',asset_url:'https://example.test/fixture.usd',
    catalog_evidence:{source:'test fixture',url:'https://example.test/fixture.usd'},
    probe_path:'/probe.py',probe_sha256:'a'.repeat(64),output_dir:'/scratch/new',expected_root_layer:'anon:test',
    source_hashes:{layout:'a'.repeat(64),runtime:'b'.repeat(64),extension:'c'.repeat(64)}};
function adapter(fault, target, preset, assembly=false) {
    const calls=[]; let count=0, busy=false, clock=0, exports=0;
    let closed=false, countFields=[1,1];
    const noun=assembly?'assembly':'layout';
    let recipe=preset;
    const buttons=[`Build ${noun}`,'Cancel build',`Frame ${noun}`,'Recover controls',`Cleanup ${noun}`,`Save ${noun} USD`,...(assembly?['Load recipe']:[])];
    const widgets=buttons.map(label=>({label,path:label,type:'Button',visible:true,enabled:true}));
    for (const [type,n] of [['StringField',assembly?4:3],['IntField',2],['FloatField',6],['CheckBox',2]]) {
        for(let i=0;i<n;i++) widgets.push({type,path:type+i,visible:true,enabled:true});
    }
    return {calls,hooks:{now:()=>clock,sleep:async ms=>{clock+=ms;}},
        invoke:async(name,args)=>{
            calls.push({name,args});
            let data={};
            if(name==='mcp_runtime_info') data={ok:true,app_profile:fault==='profile'?'isaac-sim':'usd-composer',
                tool_profile:'full',source_newer_than_import:false,restart_required_for_latest_mcp_code:false};
            if(name==='extension_capture_logs') {
                closed=fault!=='hook';
                data={capture_stop_requested:true,capture_stop_completed:closed,capture_stop_timed_out:!closed,capture_running:!closed};
            }
            if(name==='window_ui_show') assert.equal(args.name,target?.window_title || 'Asset Layout Workbench');
            if(name==='extension_get_ui_tree') data={matched_windows:[target?.window_title || 'Asset Layout Workbench'],widgets};
            if(name==='extension_activate' && args.ext_id!=='omni.kit.ui_test' || name==='extension_reload')
                assert.equal(args.ext_id,target?.extension_id || 'omni.mycompany.asset_layout');
            if(name==='extension_ui_invoke') {
                if(args.widget_path==='IntField0') countFields[0]=Number(args.text);
                if(args.widget_path==='IntField1') countFields[1]=Number(args.text);
                if(args.widget_path===`Build ${noun}`) {
                    assert.ok(closed,'load with open capture hook');
                    count=assembly?recipe.groups.reduce((n,g)=>n+g.layout.rows*g.layout.columns,0):countFields[0]*countFields[1]; busy=fault==='timeout';
                }
                if(args.widget_path==='Cancel build') busy=false;
                if(args.widget_path===`Cleanup ${noun}`) count=0;
                if(args.widget_path==='Recover controls') count=assembly?3:preset?preset.rows*preset.columns:6;
            }
            if(name==='kit_python_run') {
                const command=args.code.match(/result = _probe\.(\w+)\(/)[1];
                if(command==='prepare' && fault==='user-stage') return {ok:false,error_code:'USER_STAGE'};
                if(command==='guard' && fault==='stage-change' && count>0) return {ok:false,error_code:'STAGE_CHANGED'};
                if(command==='measure' && fault==='geometry' && count===6) return {ok:false,error_code:'BAD_GAPS',message:'Measured gap differs from requested gap'};
                if(command==='freshness' && fault==='freshness') return {ok:false,error_code:'STALE_SOURCE'};
                if(command==='check_recipe' && fault==='recipe') return {ok:false,error_code:'RECIPE_NOT_LOADED'};
                if(command==='check_export' && fault==='export') return {ok:false,error_code:'BUNDLE_HASH_MISMATCH'};
                if(command==='check_reopen' && fault==='reopen') return {ok:false,error_code:'REOPENED_GEOMETRY_MISMATCH'};
                let result={};
                if(command==='write_recipe') {
                    recipe=JSON.parse(JSON.parse(args.code.match(/result = _probe.write_recipe\(json.loads\((.*)\)\)/)[1]));
                    result={path:'/scratch/new/recipe.json'};
                }
                if(command==='freshness' && preset) result={startup_config:preset};
                if(command==='status') result={busy,error:null,count,has_session:count>0,ready:count>0};
                if(command==='cleanup') result={cleaned:fault!=='cleanup',root_layer_restored:fault!=='cleanup',camera_poses_restored:fault!=='camera_cleanup'};
                if(command==='check_export') result={path:`/scratch/new/export-${++exports}.usda`,sha256:'e'.repeat(64)};
                if(command==='record') result={path:'/scratch/new/report.json'};
                if(command==='check_reopen') result={ready:true,paths:['/Reopened/Source']};
                data={ok:true,returned:{result}};
            }
            if(name==='viewport_capture') {
                assert.equal(args.warmup_frames,30);
                assert.equal(args.settle_frames,undefined);
                data={path:args.output_path,sha256:args.output_path,pixel_variance:[12,14,3],
                    warmup_frames_used:fault==='warmup'?0:args.warmup_frames};
            }
            if(name==='viewport_frame_prims') assert.equal(args.margin,.15);
            return {content:[{type:'text',text:JSON.stringify({ok:true,status:'passed',data})}]};
        }};
}
const reviewed=c=>({accepted:true,sha256:c.sha256,finding:'Inspected real asset geometry and material'});
test('three phases require actual image review and finish with owned cleanup',async()=>{
    const a=adapter();
    let state=await run(a.invoke,{phase:'prepare',options},a.hooks);
    assert.equal(state.checkpoint,'representative_visual_review');
    assert.equal(a.calls.filter(c=>c.args.widget_path==='Build layout').length,1);
    state=await run(a.invoke,{phase:'execute',state,review:reviewed(state.representative_capture)},a.hooks);
    assert.equal(state.checkpoint,'final_visual_review');
    assert.notEqual(state.export_first.path,state.export_second.path);
    state=await run(a.invoke,{phase:'finish',state,review:{layout:reviewed(state.layout_capture),reopened:reviewed(state.reopened_capture)}},a.hooks);
    assert.equal(state.checkpoint,'passed');
    assert.equal(state.cleanup.root_layer_restored,true);
});

const target={extension_id:'omni.mycompany.custom_layout',window_title:'Custom Layout'};
const customOptions={...options,target,source_hashes:{...options.source_hashes,
    config:'d'.repeat(64),defaults:'e'.repeat(64),workflow:'f'.repeat(64),__init__:'a'.repeat(64)}};
const preset={asset_url:options.asset_url,rows:1,columns:4,gap_x_m:.4,gap_y_m:.5,
    yaw_deg:10,origin_x_m:7,origin_y_m:2,ground_z_m:0,preview_light:false};
test('authored source requires provenance and selects the source checkbox through native UI',async()=>{
    const authored={...preset,asset_url:'C:/scratch/authored/assembly.usda',source_kind:'authored'};
    const selected={...customOptions,asset_url:authored.asset_url,source_kind:'authored',
        authored_evidence:{path:authored.asset_url,sha256:'1'.repeat(64),source:'saved real assembly',dependencies:[]}};
    const a=adapter(null,target,authored);
    const state=await run(a.invoke,{phase:'prepare',options:selected},a.hooks);
    assert.equal(state.checkpoint,'representative_visual_review');
    assert.ok(a.calls.some(c=>c.args.widget_path==='CheckBox0' && c.args.action==='check'));
    assert.ok(a.calls.some(c=>c.args.widget_path==='CheckBox1' && c.args.action==='uncheck'));
    const b=adapter(null,target,authored);
    await assert.rejects(run(b.invoke,{phase:'prepare',options:{...selected,authored_evidence:undefined}},b.hooks),/provenance/);
    assert.equal(b.calls.length,0);
});
const assemblyPreset={groups:[{name:'chairs',layout:{...preset,columns:2}},{name:'tables',layout:{...preset,columns:1,asset_url:'https://example.test/table.usd'}}]};
const assemblyOptions={...customOptions,workflow:'assembly',assembly_probe_path:'/assembly_probe.py',assembly_probe_sha256:'b'.repeat(64),
    source_hashes:{...customOptions.source_hashes,assembly:'b'.repeat(64)},
    catalog_evidence:[options.catalog_evidence,{source:'test fixture',url:'https://example.test/table.usd'}]};
test('assembly adapter loads recipes, builds each group and preserves all checkpoints',async()=>{
    const a=adapter(null,target,assemblyPreset,true);
    let state=await run(a.invoke,{phase:'prepare',options:assemblyOptions},a.hooks);
    assert.equal(state.checkpoint,'representative_visual_review');
    const boot=a.calls.find(c=>c.args.code?.includes('_probe.prepare(')).args.code;
    assert.ok(boot.includes('_assembly_module.create_probe(_module)'));
    assert.ok(boot.includes('Assembly probe source changed'));
    state=await run(a.invoke,{phase:'execute',state,review:reviewed(state.representative_capture)},a.hooks);
    assert.equal(state.checkpoint,'final_visual_review');
    assert.equal(a.calls.filter(c=>c.args.widget_path==='Load recipe').length,2);
    assert.equal(a.calls.filter(c=>c.args.widget_path==='Build assembly').length,2);
    assert.equal(a.calls.filter(c=>c.args.widget_path==='Save assembly USD').length,2);
    assert.ok(a.calls.some(c=>c.args.widget_path==='StringField3' && c.args.text.endsWith('/exports')));
    state=await run(a.invoke,{phase:'finish',state,review:{layout:reviewed(state.layout_capture),reopened:reviewed(state.reopened_capture)}},a.hooks);
    assert.equal(state.checkpoint,'passed');
});
for(const fault of ['recipe','export','reopen','hook','timeout','stage-change']) {
    test(`assembly fails closed on ${fault}`,async()=>{
        const a=adapter(fault,target,assemblyPreset,true);
        let state=await run(a.invoke,{phase:'prepare',options:assemblyOptions},a.hooks);
        if(state.checkpoint==='representative_visual_review')
            state=await run(a.invoke,{phase:'execute',state,review:reviewed(state.representative_capture)},a.hooks);
        assert.equal(state.checkpoint,'failed');
        if(fault==='recipe') assert.equal(a.calls.filter(c=>c.args.widget_path==='Build assembly').length,0);
        assert.ok(state.failure);
    });
}
test('assembly options cannot silently enter the single-layout route or omit a catalog asset',async()=>{
    for(const bad of [{...assemblyOptions,workflow:'other'}, {...assemblyOptions,target:undefined},
        {...assemblyOptions,assembly_probe_sha256:undefined}]) {
        const a=adapter(null,target,assemblyPreset,true);
        await assert.rejects(run(a.invoke,{phase:'prepare',options:bad},a.hooks));
        assert.equal(a.calls.length,0);
    }
    const a=adapter(null,target,assemblyPreset,true);
    const state=await run(a.invoke,{phase:'prepare',options:{...assemblyOptions,catalog_evidence:[options.catalog_evidence]}},a.hooks);
    assert.equal(state.checkpoint,'failed');
    assert.equal(a.calls.filter(c=>c.args.widget_path==='Build assembly').length,0);
});

test('generated target uses its startup preset and identity throughout all phases',async()=>{
    const a=adapter(null,target,preset);
    let state=await run(a.invoke,{phase:'prepare',options:customOptions},a.hooks);
    assert.equal(state.checkpoint,'representative_visual_review');
    assert.deepEqual(JSON.parse(JSON.stringify(state.layout_config)),preset);
    state=await run(a.invoke,{phase:'execute',state,review:reviewed(state.representative_capture)},a.hooks);
    assert.equal(state.checkpoint,'final_visual_review');
    assert.ok(a.calls.some(c=>c.args.widget_path==='IntField1' && c.args.text==='4'));
    assert.ok(a.calls.some(c=>c.args.widget_path==='CheckBox0' && c.args.action==='uncheck'));
    state=await run(a.invoke,{phase:'finish',state,review:{layout:reviewed(state.layout_capture),reopened:reviewed(state.reopened_capture)}},a.hooks);
    assert.equal(state.checkpoint,'passed');
});
test('incomplete or malformed generated identity fails before any native call',async()=>{
    for(const bad of [
        {...customOptions,target:{...target,extension_id:'other.module'}},
        {...customOptions,target:{...target,window_title:'Asset Layout Workbench'}},
        {...customOptions,source_hashes:options.source_hashes},
    ]) {
        const a=adapter();
        await assert.rejects(run(a.invoke,{phase:'prepare',options:bad},a.hooks));
        assert.equal(a.calls.length,0);
    }
});
test('generated source/default failures stop before Build',async()=>{
    for(const fault of ['freshness','asset']) {
        const a=adapter(fault,target,{...preset,asset_url:fault==='asset'?'https://example.test/other.usd':options.asset_url});
        const state=await run(a.invoke,{phase:'prepare',options:customOptions},a.hooks);
        assert.equal(state.checkpoint,'failed');
        assert.equal(a.calls.filter(c=>c.args.widget_path==='Build layout').length,0);
    }
});
for(const fault of ['profile','user-stage','hook','timeout','stage-change','warmup']) {
    test(`fails closed on ${fault}`,async()=>{
        const a=adapter(fault);
        const state=await run(a.invoke,{phase:'prepare',options},a.hooks);
        assert.equal(state.checkpoint,'failed');
        assert.ok(state.failure);
        if(['profile','user-stage','hook'].includes(fault))
            assert.equal(a.calls.filter(c=>c.args.widget_path==='Build layout').length,0);
        if(fault==='timeout') {
            assert.ok(a.calls.some(c=>c.args.widget_path==='Cancel build'));
            assert.equal(state.cleanup.cleaned,true);
        }
    });
}
test('a forged visual acknowledgement cannot trigger the six-item build',async()=>{
    const a=adapter();
    let state=await run(a.invoke,{phase:'prepare',options},a.hooks);
    state=await run(a.invoke,{phase:'execute',state,review:{accepted:true,sha256:'wrong',finding:'ok'}},a.hooks);
    assert.equal(state.checkpoint,'failed');
    assert.equal(a.calls.filter(c=>c.args.widget_path==='Build layout').length,1);
});
test('geometry failure retains first failing step and cleanup outcome',async()=>{
    const a=adapter('geometry');
    let state=await run(a.invoke,{phase:'prepare',options},a.hooks);
    state=await run(a.invoke,{phase:'execute',state,review:reviewed(state.representative_capture)},a.hooks);
    assert.equal(state.checkpoint,'failed');
    assert.equal(state.failure.step,'probe:measure');
    assert.equal(state.failure.message,'BAD_GAPS: Measured gap differs from requested gap');
    assert.equal(state.cleanup.cleaned,true);
});
test('cleanup failure cannot be reported as passed',async()=>{
    const a=adapter('cleanup');
    let state=await run(a.invoke,{phase:'prepare',options},a.hooks);
    state=await run(a.invoke,{phase:'execute',state,review:reviewed(state.representative_capture)},a.hooks);
    state=await run(a.invoke,{phase:'finish',state,review:{layout:reviewed(state.layout_capture),reopened:reviewed(state.reopened_capture)}},a.hooks);
    assert.equal(state.checkpoint,'failed');
    assert.equal(state.cleanup.cleaned,false);
});
test('camera restoration failure cannot be reported as passed',async()=>{
    const a=adapter('camera_cleanup');
    let state=await run(a.invoke,{phase:'prepare',options},a.hooks);
    state=await run(a.invoke,{phase:'execute',state,review:reviewed(state.representative_capture)},a.hooks);
    state=await run(a.invoke,{phase:'finish',state,review:{layout:reviewed(state.layout_capture),reopened:reviewed(state.reopened_capture)}},a.hooks);
    assert.equal(state.checkpoint,'failed');
    assert.equal(state.cleanup.root_layer_restored,true);
    assert.equal(state.cleanup.camera_poses_restored,false);
});
