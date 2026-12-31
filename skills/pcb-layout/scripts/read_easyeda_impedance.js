// Read-only function for an already identified EasyEDA PCB tab. No transport or auto-execution.
async function readPcbTraces(eda, request) {
  const {binding, tab_id, snapshot_id, layer_ids, nets} = request;
  const need = (ok, why) => { if (!ok) throw new Error(why); };
  const str = x => typeof x === 'string' && x.trim().length > 0;
  const list = (a, label) => { need(Array.isArray(a), label + ' unavailable'); return a; };
  const unique = a => Array.isArray(a) && a.length > 0 && new Set(a).size === a.length;
  need([tab_id, snapshot_id, binding.project_id, binding.board_id, binding.variant,
        binding.revision, binding.frame, binding.stack_id].every(str), 'missing target or snapshot metadata');
  need(unique(nets) && nets.every(str), 'expected exact net names');
  need(unique(layer_ids) && layer_ids.every(Number.isInteger) && unique(binding.layers) &&
       binding.layers.every(str) && layer_ids.length === binding.layers.length, 'physical layer map');
  const layers = new Map(layer_ids.map((id,i) => [id, binding.layers[i]]));
  async function guard() {
    const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
    need(doc && doc.documentType === 3 && doc.tabId === tab_id && doc.uuid === binding.board_id &&
         (!doc.parentProjectUuid || doc.parentProjectUuid === binding.project_id), 'PCB tab changed or wrong');
    const project = await eda.dmt_Project.getCurrentProjectInfo();
    need(project && project.uuid === binding.project_id, 'project changed or wrong');
  }
  function state(p, key) {
    const value = p['getState_' + key]();
    need(value !== undefined && value !== null &&
         (typeof value !== 'number' || Number.isFinite(value)), 'invalid ' + key);
    return value;
  }
  const objects = Object.create(null), pads = Object.create(null), incomplete = [];
  const wanted = new Set(nets);
  const xy = (p,prefix='') => [state(p,prefix+'X'),state(p,prefix+'Y')];
  function layer(p) {
    const id = state(p,'Layer');
    if (!layers.has(id)) incomplete.push('Unmapped layer ' + id + ' on ' + state(p,'PrimitiveId'));
    return layers.get(id) || null;
  }
  await guard();
  const known = list(await eda.pcb_Net.getAllNetsName(), 'net list');
  const actualLayers = list(await eda.pcb_Layer.getAllLayers(), 'layer list');
  need(layer_ids.every(id => actualLayers.some(x => x.id === id)), 'layer map not in editor');
  for (const net of nets) {
    if (!known.includes(net)) { incomplete.push('Net not found: ' + net); continue; }
    const got = new Set();
    for (const type of ['Line','Via','Arc','Polyline']) {
      const api = eda['pcb_Primitive' + type];
      if (!api || !api.getAll) { incomplete.push(type + ' inventory unavailable: ' + net); continue; }
      for (const p of list(await api.getAll(net), type)) {
        const id = state(p,'PrimitiveId');
        need(str(id) && !objects[id] && state(p,'Net') === net, 'wrong net or duplicate ' + id);
        const item = {kind:type.toLowerCase(), net};
        if (type === 'Via') {
          Object.assign(item, {at:xy(p), drill:state(p,'HoleDiameter'), diameter:state(p,'Diameter'),
                               via_type:state(p,'ViaType')});
          // Never infer blind/buried spans from the signal's entrance and exit.
          if (item.via_type === 0) item.span = [binding.layers[0],binding.layers[binding.layers.length-1]];
          else if (p.getState_DesignRuleBlindViaName) item.rule = p.getState_DesignRuleBlindViaName();
        } else {
          Object.assign(item, {layer:layer(p), width:state(p,'LineWidth')});
          if (type === 'Polyline') item.polygon = state(p,'Polygon').getSource();
          else {
            item.a = xy(p,'Start'); item.b = xy(p,'End');
            if (type === 'Arc') item.angle = state(p,'ArcAngle');
          }
        }
        objects[id] = item; got.add(id);
      }
    }
    if (eda.pcb_Net.getAllPrimitivesByNet) {
      const independent = new Set();
      for (const p of list(await eda.pcb_Net.getAllPrimitivesByNet(net), 'net inventory')) {
        const type = state(p,'PrimitiveType'), id = state(p,'PrimitiveId');
        if (['Line','Arc','Via','Polyline'].includes(type)) independent.add(id);
        else if (!['Pad','ComponentPad','Component'].includes(type))
          incomplete.push('Review extra copper/object ' + type + ' ' + id + ' ' + net);
      }
      if (independent.size !== got.size || [...got].some(id => !independent.has(id)))
        incomplete.push('Primitive inventories disagree: ' + net);
    } else incomplete.push('Independent net inventory unavailable: ' + net);
    await guard();
  }
  function addPad(p, ref) {
    const net = p.getState_Net();
    if (!wanted.has(net)) return;
    const id = state(p,'PrimitiveId');
    const key = ref ? ref + '.' + state(p,'PadNumber') : '@' + id;
    if (pads[key] && pads[key].id === id) return;
    need(str(id) && !pads[key], 'ambiguous pad: ' + key);
    pads[key] = {id, net, layer:layer(p), at:xy(p)};
  }
  const components = list(await eda.pcb_PrimitiveComponent.getAll(), 'components');
  for (const c of components) {
    const meta = c.getState_Pads?.();
    if (Array.isArray(meta) && meta.length && !meta.some(p => wanted.has(p.net))) continue;
    const pins = c.getAllPins ? await c.getAllPins() :
      await eda.pcb_PrimitiveComponent.getAllPinsByPrimitiveId(state(c,'PrimitiveId'));
    for (const p of list(pins, 'component pads')) {
      if (!wanted.has(p.getState_Net())) continue;
      const ref = state(c,'Designator'); need(str(ref),'missing designator');
      addPad(p,ref);
    }
  }
  const seen = new Set(Object.values(pads).map(p => p.id));
  for (const net of nets) {
    for (const p of list(await eda.pcb_PrimitivePad.getAll(undefined,net), 'free pads')) {
      if (!seen.has(state(p,'PrimitiveId'))) addPad(p,null);
    }
  }
  await guard();
  return {source:'eda', binding, snapshot_id, tab_id, unit:'mil', layer_ids, nets, pads, objects, incomplete,
          copper_id:request.copper_id || null};
}
