// Prendas del perchero animado del inicio de sesión (trasladadas de propuesta-diseno/acceso-vivo.html).
// Cada prenda es un dibujo SVG en un lienzo de 240 x 330; el gancho cuelga del punto (120, 0).
// Prendas en un lienzo de 240 x 330; el gancho cuelga de (120,0).
export const DEFS=`<defs>
<pattern id="lavado" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(38)"><rect width="5" height="5" fill="#94b5d6"/><rect width="2" height="5" fill="#abc6e0"/></pattern>
<pattern id="ripstop" width="9" height="9" patternUnits="userSpaceOnUse"><rect width="9" height="9" fill="#8b8559"/><path d="M0 0h9M0 0v9" stroke="#9b956a" stroke-width="1.2"/></pattern>
<pattern id="felpa" width="4" height="4" patternUnits="userSpaceOnUse"><rect width="4" height="4" fill="#e8dfcc"/><path d="M1 0v2M3 2v2" stroke="#dbd0b9" stroke-width="1"/></pattern>
<pattern id="lana" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(30)"><rect width="6" height="6" fill="#1f6b4f"/><path d="M0 3h6" stroke="#277a5b" stroke-width="1.4"/></pattern>
<pattern id="rib" width="4" height="20" patternUnits="userSpaceOnUse"><rect width="4" height="20" fill="#174f3b"/><path d="M1 0v20" stroke="#23664d" stroke-width="1.2"/></pattern>
<pattern id="ribc" width="4" height="20" patternUnits="userSpaceOnUse"><rect width="4" height="20" fill="#d6cab1"/><path d="M1 0v20" stroke="#c3b596" stroke-width="1.2"/></pattern>
<linearGradient id="puf" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#b83a14"/><stop offset=".3" stop-color="#ff8a4f"/><stop offset=".62" stop-color="#ec5f28"/><stop offset="1" stop-color="#a22f0d"/></linearGradient>
<linearGradient id="vol" x1="0" x2="1"><stop offset="0" stop-color="#0b1230" stop-opacity=".4"/><stop offset=".22" stop-color="#fff" stop-opacity=".16"/><stop offset=".55" stop-color="#fff" stop-opacity="0"/><stop offset="1" stop-color="#0b1230" stop-opacity=".44"/></linearGradient>
<filter id="suave" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="4"/></filter></defs>`
const par=x=>x+`<g transform="translate(240 0) scale(-1 1)">${x}</g>`
const pesp='fill="none" stroke="#f0bd58" stroke-width="1.6" stroke-dasharray="5 3"'
const PANT='M74 58h92c8 80 20 166 25 246-20 7-45 7-63 1l-8-138-8 138c-18 6-43 6-63-1 5-80 17-166 25-246Z'
const roto=(x,y,w,h,r)=>`<g transform="translate(${x} ${y}) rotate(${r})"><path d="M0 4L${w*.2} 0 ${w*.5} 3 ${w*.8} 0 ${w} 5 ${w*.93} ${h*.6} ${w} ${h} ${w*.7} ${h-3} ${w*.4} ${h+1} 0 ${h-3} ${w*.06} ${h*.5}Z" fill="#31425f"/><path d="${[.2,.4,.6,.8].map(q=>`M1 ${h*q}q${w/2} ${4-q*5} ${w-2} 0`).join('')}" stroke="#f1f5fa" stroke-width="1.7" fill="none"/><path d="M0 3L-4 1M0 ${h-3}l-4 3M${w} 5l4-3M${w} ${h}l4 2" stroke="#f1f5fa" stroke-width="1.6"/></g>`
const zapato=(c)=>`<path d="M8 6C22 2 38 2 50 6c2 20 12 30 32 35 18 4 28 10 28 24v6H6C2 50 4 28 8 6Z" fill="${c}"/><path d="M50 6c2 20 12 30 32 35l-8 12C52 48 40 34 37 4Z" fill="#f4efe3"/><path d="M84 41c16 4 26 10 26 30H78c0-12 1-22 6-30Z" fill="#f4efe3"/><path d="M8 6c8-2 16-3 24-3l2 13c-10-1-20 0-28 2Z" fill="#141f3d"/><path d="M10 60C26 60 40 50 46 34l10 11C48 60 30 68 9 69Z" fill="#f2b632"/><path d="M38 16l14 3M40 25l14 2M45 34l14 0M53 42l11-3" stroke="#141f3d" stroke-width="3.4" stroke-linecap="round"/><path d="M3 68h108c3 8 0 16-8 16H12C4 84 1 76 3 68Z" fill="#f8f5ec"/><path d="M4 75h107" stroke="#d6492c" stroke-width="2.600"/><path d="M14 84h88" stroke="#b9ae98" stroke-width="3" stroke-dasharray="5 3"/>`
// En la sudadera va la percha dibujada y no una palabra: la etiqueta del formulario la dejaba cortada.
const PERCHA='<g transform="translate(120 158)" fill="none" stroke="#d6492c" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"><path d="M0 8V5c0-4 6-5 6-11a6 6 0 0 0-12-1"/><path d="M0 8-26 28h52Z"/></g>'
export const P={
hoodie:{c:'M86 68C64 73 48 84 41 100 30 140 23 188 21 238c9 8 28 9 39 5l12-88c2 34 2 70 1 106 30 8 64 8 94 0-1-36-1-72 1-106l12 88c11 4 30 3 39-5-2-50-9-98-20-138-7-16-23-27-45-32-2-24-18-34-34-34S88 44 86 68Z',f:'url(#felpa)',
 d:par('<path d="M21 226c12 7 28 8 41 5l-2 14c-11 4-30 3-39-5Z" fill="url(#ribc)"/><path d="M73 88q-6 34-1 66" fill="none" stroke="#b9ab8d" stroke-width="1.8"/>')+'<path d="M73 246c30 8 64 8 94 0v16c-30 8-64 8-94 0Z" fill="url(#ribc)"/><path d="M92 196h56l14 40c-26 6-58 6-84 0Z" fill="#e2d8c3" stroke="#b9ab8d" stroke-width="1.800"/><path d="M86 68C84 44 104 34 120 34s36 10 34 34c-3 24-20 38-34 48-14-10-31-24-34-48Z" fill="#efe7d6" stroke="#b9ab8d" stroke-width="1.500"/><path d="M97 68c0-17 11-23 23-23s23 6 23 23c-2 16-13 26-23 33-10-7-21-17-23-33Z" fill="#6e6350"/><path d="M98 64Q110 56 120 50q10 6 22 14" fill="none" stroke="#c48a4d" stroke-width="5"/><path d="M111 104c-3 18-1 30-3 46M129 104c3 16 0 26 3 40" fill="none" stroke="#d6492c" stroke-width="3.400" stroke-linecap="round"/><path d="M108 148v9M132 142v9" stroke="#8f97a8" stroke-width="4.600"/>'+PERCHA,
 t:[],p:'M84 130q8 50 0 110M154 126q-8 50 2 112M48 120q-8 56-10 110M192 120q8 56 10 110M100 206q18 12 40 2'},
puffer:{c:'M88 54C66 62 50 73 42 90 30 128 22 174 21 220c11 9 30 10 42 5l10-74c1 32 1 64 0 96 30 8 64 8 94 0-1-32-1-64 0-96l10 74c12 5 31 4 42-5-1-46-9-92-21-130-8-17-24-28-46-36-14-8-50-8-64 0Z',f:'#ec5f28',
 d:'<g clip-path="url(#k)">'+[56,82,108,134,160,186,212,238].map(y=>`<path d="M0 ${y}Q120 ${y+12} 240 ${y}V${y+26}Q120 ${y+38} 0 ${y+26}Z" fill="url(#puf)"/>`).join('')+'</g>'+par('<path d="M73 96q-7 28 0 56" fill="none" stroke="#7d2307" stroke-width="3"/><path d="M84 204l20 14" stroke="#7d2307" stroke-width="4" stroke-linecap="round"/><path d="M20 214c13 8 31 9 44 5l-1 8c-12 5-32 4-43-5Z" fill="#241a1c"/>')+'<path d="M73 241c30 8 64 8 94 0v8c-30 8-64 8-94 0Z" fill="#241a1c"/><path d="M86 55c14-11 54-11 68 0l-4 26c-18 8-42 8-60 0Z" fill="#ff8a4f" stroke="#a22f0d" stroke-width="1.500"/><path d="M92 57c12-7 44-7 56 0-14 8-42 8-56 0Z" fill="#241a1c"/><path d="M120 62v190" stroke="#241a1c" stroke-width="7"/><path d="M120 62v190" stroke="#d9dee8" stroke-width="3" stroke-dasharray="2 2"/><path d="M117 92h6v13h-6Z" fill="#e9edf5"/><rect x="134" y="112" width="27" height="17" rx="2" fill="#241a1c"/>',
 t:[['507',147.5,125.5,13,'#f2b632',0]],p:'M88 100q8 60 0 130M152 100q-8 60 0 130M46 110q-8 50-8 100M194 110q8 50 8 100'},
cargo:{c:PANT,f:'url(#ripstop)',
 d:par('<path d="M60 150l40 4-3 50-42-5Z" fill="#7d774c" stroke="#555030" stroke-width="1.600"/><path d="M58 146l43 4-1 17-43-4Z" fill="#969067" stroke="#555030" stroke-width="1.600"/><path d="M78 148v68" stroke="#2c2b1e" stroke-width="4.500"/><path d="M74 170h9v8h-9Z" fill="#c9cfda"/><path d="M78 80q-2 22-16 34M54 236q24 8 54 4M50 286q30 8 62 2" fill="none" stroke="#555030" stroke-width="1.800"/><path d="M64 290q-6 12-2 24M70 291q2 12 8 20" stroke="#2c2b1e" stroke-width="2.600" fill="none" stroke-linecap="round"/>')+'<path d="M73 57h94l1 18H72Z" fill="#6f6a42"/><path d="M72 66h96" stroke="#1d1c16" stroke-width="9"/><path d="M110 59h20v14h-20Z" fill="#aeb6c5" stroke="#5c6475" stroke-width="1.500"/><path d="M131 69l3 46h8l-2-46Z" fill="#1d1c16"/><path d="M120 76v90" stroke="#555030" stroke-width="2"/>',
 p:'M92 100q-8 90-12 190M108 170q-8 60-6 120M148 100q8 90 12 190M132 170q8 60 6 120M64 222q20 12 40 2M134 222q22 12 42 0'},
camiseta:{c:'M88 62C66 67 47 77 37 90L12 152c11 11 31 18 47 18l12-27c2 40 2 82 0 122 32 6 66 6 98 0-2-40-2-82 0-122l12 27c16 0 36-7 47-18L203 90c-10-13-29-23-51-28-8 20-56 20-64 0Z',f:'#34363f',
 d:'<circle cx="120" cy="151" r="39" fill="#f2b632"/><path d="M80 158h80M80 168h80M82 177h76M88 185h64" stroke="#34363f" stroke-width="3.600"/><path d="M120 136v-5c0-5 8-5 8-12a8 8 0 0 0-16-1M120 136l-41 25q-5 6 3 6h76q8 0 3-6Z" fill="none" stroke="#e5492d" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/><path d="M88 62c8 20 56 20 64 0l7 2c-10 29-68 29-78 0Z" fill="#25272e"/>'+par('<path d="M15 145c12 10 30 17 46 18" fill="none" stroke="#7a7d89" stroke-width="1.400" stroke-dasharray="4 3"/>')+'<path d="M71 259c32 6 66 6 98 0" fill="none" stroke="#7a7d89" stroke-width="1.400" stroke-dasharray="4 3"/>',
 t:[['CALLE 507',120,219,21,'#f4efe3',0],['PANAMÁ',120,236,11,'#f2b632',0]],p:'M90 120q-10 70-2 140M152 110q10 70 2 150M60 110l12 46M180 110l-12 46M116 196q8 40 0 66'},
universitaria:{c:'M88 60C68 67 52 76 45 88 34 128 27 176 24 226c10 8 27 9 38 5l11-80v98c30 7 64 7 94 0v-98l11 80c11 4 28 3 38-5-3-50-10-98-21-138-7-12-23-21-43-28-12 12-52 12-64 0Z',f:'url(#lana)',
 d:par('<path d="M74 66C58 73 49 80 45 88 34 128 27 176 24 226c10 8 27 9 38 5l11-80c-3-30-3-58 1-85Z" fill="#f1e7d2" stroke="#b9ab8d" stroke-width="1.200"/><path d="M25 210c11 7 27 8 39 5l-2 17c-11 4-28 3-38-5Z" fill="url(#rib)"/><path d="M25 215c11 7 27 8 39 5M24 222c11 7 27 8 38 5" fill="none" stroke="#f2b632" stroke-width="2.400"/><path d="M82 190l14 26" stroke="#f1e7d2" stroke-width="6" stroke-linecap="round"/>')+'<path d="M73 232c30 7 64 7 94 0v18c-30 7-64 7-94 0Z" fill="url(#rib)"/><path d="M73 238c30 7 64 7 94 0M73 245c30 7 64 7 94 0" fill="none" stroke="#f2b632" stroke-width="2.600"/><path d="M86 60c10 14 22 24 34 30 12-6 24-16 34-30l-9-5c-12 10-38 10-50 0Z" fill="url(#rib)"/><path d="M90 58c9 12 19 21 30 26 11-5 21-14 30-26" fill="none" stroke="#f2b632" stroke-width="2.600"/><path d="M120 90v158" stroke="#0f3a2a" stroke-width="2.400"/><g fill="#f1e7d2" stroke="#8f8468"><circle cx="125" cy="104" r="3.600"/><circle cx="125" cy="134" r="3.600"/><circle cx="125" cy="164" r="3.600"/><circle cx="125" cy="194" r="3.600"/><circle cx="125" cy="222" r="3.600"/></g>',
 t:[['P',96,146,50,'#f2b632',5]],p:'M84 150q6 40 0 84M152 100q-8 70 2 134M48 116q-8 50-9 90M192 116q8 50 9 90'},
jean:{c:PANT,f:'url(#lavado)',
 d:'<path d="M96 110q-18 60-22 120M144 110q18 60 22 120" stroke="#dbe8f4" stroke-opacity=".55" stroke-width="20" fill="none" filter="url(#suave)"/>'+roto(66,186,36,25,-3)+roto(140,160,30,18,4)+roto(146,222,34,24,3)+roto(64,126,20,10,-4)+'<path d="M73 57h94l1 18H72Z" fill="#7fa3c8" stroke="#4d7098" stroke-width="1.200"/>'+par(`<path d="M76 80q6 27 32 29M74 96Q62 200 56 298M50 292q30 9 62 3" ${pesp}/>`)+`<path d="M120 76v60q13-4 13-30V78" ${pesp}/><path d="M120 76v90" stroke="#4d7098" stroke-width="2"/><circle cx="120" cy="66" r="4" fill="#d9a441" stroke="#7a5414"/><g fill="#7fa3c8" stroke="#f0bd58"><rect x="84" y="54" width="6" height="24" rx="1"/><rect x="150" y="54" width="6" height="24" rx="1"/></g><path d="M153 72C160 128 190 132 178 92M153 72C150 148 196 158 177 96" fill="none" stroke="#39465e" stroke-width="5" stroke-dasharray="6 2"/><path d="M153 72C160 128 190 132 178 92M153 72C150 148 196 158 177 96" fill="none" stroke="#e8edf6" stroke-width="3" stroke-dasharray="5 3"/>`,
 p:'M92 120q-10 90-12 170M108 170q-8 60-6 120M148 120q10 90 12 170M132 170q8 60 6 120'},
zapatillas:{libre:1,c:'M0 0',f:'none',d:'<path d="M112 4C96 50 84 78 80 112M128 4c14 60 22 84 26 128M112 4q8-8 16 0M80 112q-16 14-26 8M154 132q16 12 26 4" fill="none" stroke="#f4efe3" stroke-width="4" stroke-linecap="round"/><g transform="translate(96 92) rotate(58)">'+zapato('#b9321c')+'</g><g transform="translate(172 116) rotate(74)">'+zapato('#d6492c')+'</g>',p:'M0 0'}}

export const ORDEN = ['hoodie', 'cargo', 'universitaria', 'zapatillas', 'camiseta', 'jean', 'puffer']
export const ANCHO={hoodie:218,puffer:218,universitaria:212,camiseta:212,cargo:150,jean:150,zapatillas:176}
export const GANCHO='<path d="M120 37v-9c0-7 12-8 12-18a12 12 0 0 0-24-2" fill="none" stroke="#dfe5f2" stroke-width="4" stroke-linecap="round"/><path d="M62 72Q88 50 120 36q32 14 58 36" fill="none" stroke="#8a5a2c" stroke-width="9" stroke-linecap="round"/><path d="M64 69Q90 48 120 34q30 14 56 35" fill="none" stroke="#c48a4d" stroke-width="3" stroke-linecap="round"/>'
const recorte=o=>`<clipPath id="k"><path d="${o.c}"/></clipPath>`
const base=o=>recorte(o)+`<path d="${o.c}" fill="#0a1026" opacity=".42" transform="translate(12 12)" filter="url(#suave)"/><path d="${o.c}" fill="${o.f}"/>${o.d}`
const pliegues=o=>recorte(o)+`<g clip-path="url(#k)"><path d="${o.p}" fill="none" stroke="#0b1230" stroke-opacity=".3" stroke-width="9" filter="url(#suave)"/><path d="${o.p}" transform="translate(9 0)" fill="none" stroke="#fff" stroke-opacity=".24" stroke-width="5" filter="url(#suave)"/><rect width="240" height="330" fill="url(#vol)"/></g>`
// Se dibuja una sola vez cada prenda (a buena resolución) y después solo se mueve la imagen.
const capa = async (x) => {
  const m = new Image()
  m.src = 'data:image/svg+xml,' + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="-10 -10 270 360" width="810" height="1080">${DEFS}${x}</svg>`)
  await m.decode()
  return m
}
const imagen = async (x, o) => {
  const c = document.createElement('canvas')
  c.width = 810
  c.height = 1080
  const q = c.getContext('2d')
  q.drawImage(await capa(x), 0, 0)
  if (!o) return c
  q.setTransform(3, 0, 0, 3, 30, 30)
  q.textAlign = 'center'
  for (const [t, x0, y, z, col, borde] of o.t || []) {
    q.font = `900 ${z}px Archivo`
    q.fontStretch = 'extra-condensed'
    q.lineJoin = 'round'
    if (borde) {
      q.lineWidth = borde * 2
      q.strokeStyle = '#f1e7d2'
      q.strokeText(t, x0, y)
    }
    q.fillStyle = col
    q.fillText(t, x0, y)
  }
  q.setTransform(1, 0, 0, 1, 0, 0)
  q.drawImage(await capa(pliegues(o)), 0, 0)
  return c
}

// Carga la tipografía y dibuja el gancho y cada prenda. Devuelve { gancho, img }.
export async function crearImagenes() {
  await document.fonts.load('900 20px Archivo')
  const [gancho, ...telas] = await Promise.all([imagen(GANCHO), ...ORDEN.map((n) => imagen(base(P[n]), P[n]))])
  const img = {}
  ORDEN.forEach((n, i) => {
    img[n] = telas[i]
  })
  return { gancho, img }
}
