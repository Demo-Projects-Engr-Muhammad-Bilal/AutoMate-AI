const fs=require("fs");
const b=fs.readFileSync("CarConcept.glb");
const jl=b.readUInt32LE(12); const j=JSON.parse(b.slice(20,20+jl).toString());
const binStart=20+jl+8; const bin=b.slice(binStart);
const DROP=new RegExp(process.argv[2]||"^(BodyWindshieldWipers|BodyWindshieldWipersBase|Wheel.*BrakePad|BodyHoodInterior.*|BodyHoodUnder|Engine|InteriorCage|InteriorPillar|InteriorSeatsFrame.*|InteriorDoor.*|InteriorRear.*|InteriorFloor.*|InteriorMid|InteriorDash.*|InteriorPedal.*|InteriorSteeringBase|InteriorSteeringCylinder|InteriorSteeringDash.*|InteriorSteeringHandle.*|License Plate|BodyWindshieldGasket|BodyDoor.WindowGasket)$");
const VARIANT=2; // Torched Graphite
const sz={5120:1,5121:1,5122:2,5123:2,5125:4,5126:4}, nc={SCALAR:1,VEC2:2,VEC3:3,VEC4:4,MAT4:16};
// 1. drop nodes, apply variant
const keptMeshes=new Set();
const removed=[];
for(const n of j.nodes){ if(n.mesh===undefined) continue; if(DROP.test(n.name||"")){ removed.push(n.name); delete n.mesh; continue; } keptMeshes.add(n.mesh); }
for(const mi of keptMeshes){ for(const p of j.meshes[mi].primitives){ const e=p.extensions&&p.extensions.KHR_materials_variants; if(e){ const m=e.mappings.find(m=>m.variants.includes(VARIANT)); if(m) p.material=m.material; delete p.extensions.KHR_materials_variants; if(!Object.keys(p.extensions).length) delete p.extensions; } } }
// 2. collect used meshes/materials/textures/images
const meshList=[...keptMeshes].sort((a,b)=>a-b); const meshMap=new Map(meshList.map((m,i)=>[m,i]));
const usedMats=new Set(); for(const mi of meshList) for(const p of j.meshes[mi].primitives) if(p.material!==undefined) usedMats.add(p.material);
const matList=[...usedMats].sort((a,b)=>a-b); const matMap=new Map(matList.map((m,i)=>[m,i]));
const usedTex=new Set(); const walk=(o,f)=>{ if(Array.isArray(o)) o.forEach(x=>walk(x,f)); else if(o&&typeof o==="object"){ for(const [k,v] of Object.entries(o)){ if(v&&typeof v==="object"&&!Array.isArray(v)&&typeof v.index==="number"&&/texture/i.test(k)) f(v); else walk(v,f);} } };
for(const mi of matList) walk(j.materials[mi],t=>usedTex.add(t.index));
const texList=[...usedTex].sort((a,b)=>a-b); const texMap=new Map(texList.map((t,i)=>[t,i]));
const usedImg=new Set(texList.map(t=>j.textures[t].source)); const imgList=[...usedImg].sort((a,b)=>a-b); const imgMap=new Map(imgList.map((t,i)=>[t,i]));
// 3. rebuild buffer
const chunks=[]; let off=0; const newBV=[]; const newAcc=[]; const accMap=new Map();
const addBytes=(buf,extra={})=>{ const pad=(4-off%4)%4; if(pad){chunks.push(Buffer.alloc(pad)); off+=pad;} newBV.push({buffer:0,byteOffset:off,byteLength:buf.length,...extra}); chunks.push(buf); off+=buf.length; return newBV.length-1; };
const mapAcc=(ai,isIndex)=>{ if(accMap.has(ai)) return accMap.get(ai); const a=j.accessors[ai]; const bv=j.bufferViews[a.bufferView]; const es=sz[a.componentType]*nc[a.type]; const stride=bv.byteStride||es; const start=(bv.byteOffset||0)+(a.byteOffset||0); const out=Buffer.alloc(a.count*es); for(let i=0;i<a.count;i++) bin.copy(out,i*es,start+i*stride,start+i*stride+es); const idx=addBytes(out,{target:isIndex?34963:34962}); const na={...a,bufferView:idx,byteOffset:0}; delete na.sparse; newAcc.push(na); accMap.set(ai,newAcc.length-1); return newAcc.length-1; };
const newMeshes=meshList.map(mi=>{ const m=JSON.parse(JSON.stringify(j.meshes[mi])); for(const p of m.primitives){ for(const k of Object.keys(p.attributes)){ if(k==="TANGENT"){delete p.attributes[k];continue;} p.attributes[k]=mapAcc(p.attributes[k],false);} if(p.indices!==undefined) p.indices=mapAcc(p.indices,true); if(p.material!==undefined) p.material=matMap.get(p.material);} return m; });
// images raw out for conversion
fs.mkdirSync("imgs",{recursive:true});
const imgMeta=imgList.map((ii,k)=>{ const bv=j.bufferViews[j.images[ii].bufferView]; const data=bin.slice(bv.byteOffset||0,(bv.byteOffset||0)+bv.byteLength); fs.writeFileSync(`imgs/${k}.png`,data); return {k,bytes:data.length}; });
const newMats=matList.map(mi=>{ const m=JSON.parse(JSON.stringify(j.materials[mi])); walk(m,t=>{t.index=texMap.get(t.index);}); return m; });
const newTex=texList.map(t=>({...j.textures[t],source:imgMap.get(j.textures[t].source)}));
fs.writeFileSync("slim-stage.json",JSON.stringify({gltf:{asset:j.asset,extensionsUsed:j.extensionsUsed.filter(e=>e!=="KHR_materials_variants"),scene:j.scene,scenes:j.scenes,nodes:j.nodes.map(n=>{const m={...n}; if(m.mesh!==undefined) m.mesh=meshMap.get(m.mesh); return m;}),meshes:newMeshes,materials:newMats,textures:newTex,samplers:j.samplers,accessors:newAcc,bufferViews:newBV,images:imgMeta},imgMeta,geomBytes:off}));
fs.writeFileSync("slim-geom.bin",Buffer.concat(chunks));
console.log("removed",removed.length,"meshes kept",meshList.length,"mats",matList.length,"tex",texList.length,"geom bytes",off,"img bytes",imgMeta.reduce((s,x)=>s+x.bytes,0));
