const fs=require("fs"); const st=JSON.parse(fs.readFileSync("slim-stage.json")); const g=st.gltf; let geom=fs.readFileSync("slim-geom.bin"); const chunks=[geom]; let off=geom.length;
g.images=[]; for(const m of st.imgMeta){ const d=fs.readFileSync(`imgs/${m.k}.webp`); const pad=(4-off%4)%4; if(pad){chunks.push(Buffer.alloc(pad)); off+=pad;} g.bufferViews.push({buffer:0,byteOffset:off,byteLength:d.length}); chunks.push(d); off+=d.length; g.images.push({bufferView:g.bufferViews.length-1,mimeType:"image/webp"}); }
g.textures=g.textures.map(t=>({sampler:t.sampler,extensions:{EXT_texture_webp:{source:t.source}}})); g.textures.forEach(t=>{ if(t.sampler===undefined) delete t.sampler; });
g.extensionsUsed=[...new Set([...(g.extensionsUsed||[]),"EXT_texture_webp"])]; g.extensionsRequired=["EXT_texture_webp"];
const pad=(4-off%4)%4; if(pad){chunks.push(Buffer.alloc(pad)); off+=pad;} g.buffers=[{byteLength:off}];
const bin=Buffer.concat(chunks); let js=Buffer.from(JSON.stringify(g)); const jp=(4-js.length%4)%4; js=Buffer.concat([js,Buffer.alloc(jp,0x20)]);
const hdr=Buffer.alloc(12); hdr.write("glTF",0); hdr.writeUInt32LE(2,4); hdr.writeUInt32LE(12+8+js.length+8+bin.length,8);
const jh=Buffer.alloc(8); jh.writeUInt32LE(js.length,0); jh.write("JSON",4); const bh=Buffer.alloc(8); bh.writeUInt32LE(bin.length,0); bh.write("BIN\0",4);
fs.writeFileSync(process.argv[2]||"car-slim.glb",Buffer.concat([hdr,jh,js,bh,bin])); console.log("glb bytes",12+8+js.length+8+bin.length);
