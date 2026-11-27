const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const test = require('node:test');
const run = vm.runInNewContext(fs.readFileSync(process.argv[2], 'utf8'), {setTimeout});
const sha = 'a'.repeat(64);
const options = {
    token:'0123456789abcdef', probe_path:'C:/proof/workcell_probe.py', probe_sha256:sha,
    base_probe_path:'C:/proof/asset_layout_probe.py',base_probe_sha256:sha,
    output_dir:'C:/proof/output',expected_root_layer:'anon:owned',
    task:'obstacle_brake',configuration:{origin:[0,0,0]},
    evidence_assertions:[{path:'approach_distance',min:.15}],
    asset_evidence:[{url:'https://example.test/jetbot.usd',source:'catalog'}],
    source_hashes:Object.fromEntries(['catalog','engine','scene','compat','runtime','panel',
        'settling','setup_file','extension'].map(k=>[k,sha])),
};
function adapter(fault) {
    let section='', config='{}', setup='', exported=false, stage='empty', ticks=0;
    const calls=[];
    const ok=data=>({ok:true,data});
    const w=(type,label,value)=>({type,label,value,path:type+':'+label,visible:true,enabled:true});
    const tree=()=>({
        matched_windows:['Robot Workcell Tasks'],
        widgets:[
            w('ComboBox','task_selector',8),w('StringField','task_config',config),
            ...['Spawn / Bind','Start','Stop Task','Check Setup','Cleanup','Frame Scene'].map(s=>w('Button',s)),
            ...['Task setup','Export result'].flatMap(s=>[w('Label',s),w('CollapsableFrame',s)]),
            w('Label','Setup checks passed. Snapshot only; Spawn / Bind rechecks.'),
            // Native tree reports these children visible even while collapsed.
            w('StringField','setup_file',setup),w('Button','Save Setup'),w('Button','Load Setup'),
            w('StringField','export_directory',''),w('Button','Export Result'),
        ],
    });
    const invoke=async(name,args)=>{
        calls.push({name,args});
        if(name==='mcp_runtime_info')return ok({app_profile:fault==='profile'?'usd-composer':'isaac-sim',
            tool_profile:'full',source_newer_than_import:fault==='stale',restart_required_for_latest_mcp_code:false});
        if(name==='extension_get_info')return ok({ok:true,ext_id:'omni.mycompany.workcell_tasks',info:{enabled:true}});
        if(name==='window_ui_show')return ok({});
        if(name==='extension_get_ui_tree')return ok(tree());
        if(name==='extension_capture_logs')return ok({capture_stop_requested:true,capture_stop_completed:fault!=='logs',
            capture_stop_timed_out:false,capture_running:fault==='logs'});
        if(name==='kit_python_run'){
            const command=args.code.match(/\.probe\.(\w+)\(/)[1];
            let result={};
            if(command==='prepare') result={configuration:options.configuration,task_index:8,setup_path:'C:/proof/output/setup.json',export_directory:'C:/proof/output/exports'};
            if(command==='guard' && fault==='stage_change' && stage!=='empty')throw Error('Active Stage changed');
            if(command==='section_state')result={collapsed:section!==(args.code.includes('Task setup')?'Task setup':'Export result')};
            if(command==='status') result={state:stage,busy:false,error:fault==='physics'?'Measured collision':'',root:'/World/Owned'};
            if(command==='success') {
                if(fault==='measured')throw Error('Measured evidence outside bound');
                result={snapshot:{state:'succeeded'},measured:{approach_distance:.64}};
            }
            if(command==='check_export') {
                if(!exported||fault==='export')throw Error('Export differs');
                result={sha256:sha,matches_snapshot:true};
            }
            if(command==='cleanup')result={cleaned:stage==='empty',camera_poses_restored:fault!=='camera'};
            if(command==='record')result={path:'C:/proof/output/report.json'};
            return ok({ok:true,returned:{result}});
        }
        if(name==='extension_ui_invoke'){
            const label=args.widget_path.split(':')[1];
            if(args.action==='type'){
                if(label==='task_config')config=args.text;
                if(label==='setup_file')setup=args.text;
            }
            if(['Task setup','Export result'].includes(label)&&fault!=='header_stuck')section=section===label?'':label;
            if(label==='Load Setup' && fault==='settings')config='{}';
            if(label==='Spawn / Bind')stage='ready';
            if(label==='Cleanup')stage='empty';
            if(label==='Export Result')exported=true;
            let returnedValue = fault==='input_ignored'?'':args.text;
            if(label==='task_config' && fault!=='input_ignored')
                returnedValue = fault==='config_changed'?'{"origin":[9,9,9]}':args.text+'\n';
            return ok({post_state:{value:returnedValue}});
        }
        if(name==='extension_ui_run_and_wait'){
            stage=fault==='physics'?'failed':'succeeded';
            return ok({wait_passed:fault!=='physics',timed_out:fault==='physics'});
        }
        if(['simulation_play','simulation_stop'].includes(name))return ok({});
        if(name==='viewport_capture')return ok({path:args.output_path,sha256:sha,warmup_frames_used:30,pixel_variance:[fault==='blank'?0:20]});
        throw Error('Unexpected native tool '+name);
    };
    return {calls,invoke,hooks:{now:()=>ticks++,sleep:async()=>{ticks+=1000;}}};
}
const review=()=>({accepted:true,sha256:sha,finding:'Actual scene inspected'});
async function phases(a,until='acknowledge') {
    let state=await run(a.invoke,{phase:'prepare',options},a.hooks);
    for(const phase of ['execute','finish','acknowledge']){
        if(state.checkpoint==='failed')break;
        state=await run(a.invoke,{phase,state,review:review()},a.hooks);
        if(phase===until)break;
    }
    return state;
}
test('native setup, execution, export and three visual checkpoints',async()=>{
    const a=adapter(), state=await phases(a);
    assert.equal(state.checkpoint,'passed');
    assert.ok(a.calls.some(c=>c.name==='extension_ui_run_and_wait'&&c.args.wait_property_name==='workcell:state'));
    assert.equal(a.calls.filter(c=>c.name==='viewport_capture').length,3);
    assert.ok(a.calls.find(c=>c.args.widget_path==='Button:Save Setup'));
    assert.ok(a.calls.find(c=>c.args.widget_path==='Button:Load Setup'));
    const close=a.calls.findIndex(c=>c.name==='extension_capture_logs');
    const spawn=a.calls.findIndex(c=>c.args.widget_path==='Button:Spawn / Bind');
    assert.ok(close<spawn);
});
for(const fault of ['profile','stale','logs','settings','physics','measured','export','camera','blank','stage_change','header_stuck','input_ignored','config_changed']){
    test('fails closed on '+fault,async()=>{
        const a=adapter(fault),state=await phases(a);
        assert.equal(state.checkpoint,'failed');
        assert.ok(state.failure||state.log_error);
        if(['profile','stale','logs','settings','header_stuck','input_ignored','config_changed'].includes(fault))
            assert.ok(!a.calls.some(c=>c.args.widget_path==='Button:Spawn / Bind'));
        if(fault==='stage_change')
            assert.ok(!a.calls.some(c=>c.name==='simulation_stop'));
    });
}
test('unreviewed station cannot start physics',async()=>{
    const a=adapter();
    let state=await run(a.invoke,{phase:'prepare',options},a.hooks);
    state=await run(a.invoke,{phase:'execute',state,review:{...review(),sha256:'wrong'}},a.hooks);
    assert.equal(state.checkpoint,'failed');
    assert.ok(!a.calls.some(c=>c.name==='simulation_play'));
});
test('measured results still need cleanup visual review',async()=>{
    const a=adapter(),state=await phases(a,'finish');
    assert.equal(state.checkpoint,'cleanup_visual_review');
    const next=await run(a.invoke,{phase:'acknowledge',state,review:{accepted:false}},a.hooks);
    assert.equal(next.checkpoint,'failed');
});
