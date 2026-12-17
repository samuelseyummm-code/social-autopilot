/* stage.js: the set. One key light that follows the focus, a dimmer world around it, a real lens (depth of field,
   motion blur, bloom, grain) and helpers for building things. STAGE.open(film, canvas) → D, with D.seek(t). */
(function () {
  const { EASE, cl, lerp, mix } = MOTION;
  // light set-ups. from = where the key stands relative to the focus; powers are tuned for the film curve below.
  const LIGHTS = {
    pool: { from: [1.1, 5.2, 2.4], angle: .34, key: '#ffe2bd', keyP: 5.2, fill: '#33456b', fillP: .34, rim: '#8fb4ff', rimP: 1.7, backdrop: '#0b1018', top: '#04060a', env: .16, edge: .42 },
    window: { from: [-4.6, 3.9, 2.9], angle: .40, key: '#ffd3a0', keyP: 5.6, fill: '#3d4f72', fillP: .50, rim: '#ffb36b', rimP: .8, backdrop: '#1c222c', top: '#0c0f15', env: .22, edge: .50, gobo: 1 },
    dusk: { from: [4.6, 2.2, .9], angle: .56, key: '#ff9a4d', keyP: 6.2, fill: '#4a63a3', fillP: .75, rim: '#ffbe7d', rimP: 1.2, backdrop: '#3a3557', top: '#141833', env: .30, edge: .55 },
    backlit: { from: [3.6, 3.6, -1.5], angle: .52, key: '#fff0d8', keyP: 5.2, fill: '#5a6d92', fillP: 1.15, rim: '#ffffff', rimP: 2.4, backdrop: '#18202c', top: '#070a10', env: .22, edge: .45 },
    day: { from: [2.8, 5.4, 4.2], angle: .55, key: '#fff4e2', keyP: 3.6, fill: '#9fb6d8', fillP: .75, rim: '#ffffff', rimP: .7, backdrop: '#5f7088', top: '#3b4b63', env: .36, edge: .62 },
  };
  const QUAD = 'varying vec2 v; void main(){ v=uv; gl_Position=vec4(position.xy,0.,1.); }';
  const FX = {
    // thin-lens blur: how far each pixel sits from the focus plane decides how wide its light spreads
    dof: `varying vec2 v; uniform sampler2D a,d; uniform vec2 px; uniform float near,far,foc,ap,maxr; 
      float z(vec2 u){ float q=texture2D(d,u).x; return near*far/(far-(far-near)*q); }
      float coc(float e){ return clamp(ap*(e-foc)/e,-1.,1.)*maxr; }
      void main(){ float zc=z(v), c=coc(zc), R=max(abs(c),.0); vec3 s=min(texture2D(a,v).rgb,vec3(12.)); float w=1.; 
        for(int i=1;i<44;i++){ float f=sqrt(float(i)/44.), g=float(i)*2.39996; vec2 o=vec2(cos(g),sin(g))*f; vec2 u=v+o*maxr*px; float zs=z(u), cs=coc(zs), r=f*maxr;
          float m = zs>zc ? min(abs(cs),R*1.15) : abs(cs); float k=smoothstep(r-1.5,r+1.5,m); s+=min(texture2D(a,u).rgb,vec3(12.))*k; w+=k; }
        gl_FragColor=vec4(s/w,1.); }`,
    add: 'varying vec2 v; uniform sampler2D a; uniform float k,lift; void main(){ vec3 c=texture2D(a,v).rgb; if(lift>0.){ float l=max(c.r,max(c.g,c.b)); c*=1.+lift*pow(l,5.); } gl_FragColor=vec4(c*k,1.); }',
    down: `varying vec2 v; uniform sampler2D a; uniform vec2 px; uniform float th; vec3 s(vec2 o){ vec3 c=min(texture2D(a,v+o*px).rgb,vec3(20.)); if(th>0.){ float l=max(c.r,max(c.g,c.b)); c*=smoothstep(th*.6,th*1.6,l); } return c; }
      void main(){ gl_FragColor=vec4((s(vec2(0))*4.+s(vec2(1,1))+s(vec2(-1,1))+s(vec2(1,-1))+s(vec2(-1,-1)) + 2.*(s(vec2(1.6,0))+s(vec2(-1.6,0))+s(vec2(0,1.6))+s(vec2(0,-1.6))))/16.,1.); }`,
    up: `varying vec2 v; uniform sampler2D a,b; uniform vec2 px; uniform float k; vec3 s(vec2 o){ return texture2D(a,v+o*px).rgb; }
      void main(){ gl_FragColor=vec4(texture2D(b,v).rgb+k*(s(vec2(0))*4.+2.*(s(vec2(1,0))+s(vec2(-1,0))+s(vec2(0,1))+s(vec2(0,-1)))+s(vec2(1,1))+s(vec2(-1,1))+s(vec2(1,-1))+s(vec2(-1,-1)))/16.,1.); }`,
    print: `varying vec2 v; uniform sampler2D a,b,txt; uniform vec2 f; uniform float asp,bl,ex,edge,rad,gr,seed,sat,vig,film,hasT; uniform vec3 sh;
      float h(vec2 p){ p=fract(p*vec2(443.897,441.423)+seed); p+=dot(p,p.yx+19.19); return fract((p.x+p.y)*p.x); }
      void main(){ vec3 c=texture2D(a,v).rgb+texture2D(b,v).rgb*bl; vec2 q=(v-f)*vec2(asp,1.); float d=length(q*vec2(1.,.82));
        c*=mix(1.,edge,smoothstep(rad*.55,rad*2.1,d)); vec2 w=(v-.5)*vec2(1.,.9); c*=1.-vig*smoothstep(.22,.85,dot(w,w)*2.4); c*=ex;
        if(film>.5) c=clamp((c*(2.51*c+.03))/(c*(2.43*c+.59)+.14),0.,1.); else { vec3 o=max(c-.82,0.); c=min(c,.82)+.18*(1.-exp(-o*3.)); }
        float l=dot(c,vec3(.2126,.7152,.0722)); c=mix(vec3(l),c,sat); c+=sh*(1.-smoothstep(0.,.35,l))*.5;
        vec3 s=mix(c*12.92,1.055*pow(max(c,0.),vec3(1./2.4))-.055,step(.0031308,c));
        if(hasT>.5){ vec4 t=texture2D(txt,v); s=s*(1.-t.a)+t.rgb; }
        s+=(h(v*vec2(913.,1621.))+h(v.yx*vec2(1291.,727.))-1.)*gr; gl_FragColor=vec4(s,1.); }`,
  };

  function open(film, canvas, scale = 1) {
    const spec = film.spec, [W, H] = film.size, is3 = (spec.stage || '3d') === '3d', T = THREE, pick = spec.look || {}, name = pick.light || 'pool';
    if (!LIGHTS[name]) throw Error(`look.light "${name}" is not one of ${Object.keys(LIGHTS).join(', ')}`);
    const L = { ...LIGHTS[name], ...pick }, marks = {}, D = { THREE: T, film, W, H, look: L, is3 };
    const R = new T.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
    const pw = Math.round(W * scale / 2) * 2, ph = Math.round(H * scale / 2) * 2; R.setPixelRatio(1); R.setSize(pw, ph, false); R.autoClear = true; R.toneMapping = T.NoToneMapping;
    R.shadowMap.enabled = is3; R.shadowMap.type = T.PCFShadowMap;
    const C = (h) => new T.Color(h), V = (a) => a && a.isVector3 ? a.clone() : new T.Vector3(...a);

    // ---------- seeded chance and smooth wander (never Math.random: the same second must always draw the same frame)
    D.rnd = (n) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
    D.wander = (t, seed = 0) => (Math.sin(t * 1.07 + seed * 5.1) + Math.sin(t * 1.83 + seed * 2.3) * .6 + Math.sin(t * .61 + seed * 9.7) * .8) / 2.4;
    Object.assign(D, { ease: EASE, clamp: cl, lerp, mix, part: (t, a, b, e = 'io') => EASE[e](cl((t - a) / (b - a))) });
    D.mark = (n, what) => { marks[n] = what; return what; };                                   // name a thing so light, focus and camera can find it

    // ---------- post chain
    const half = { type: T.HalfFloatType, minFilter: T.LinearFilter, magFilter: T.LinearFilter, depthBuffer: false };
    const sceneRT = is3 ? new T.WebGLRenderTarget(pw, ph, { type: T.HalfFloatType, samples: 4, depthTexture: new T.DepthTexture(pw, ph, T.UnsignedIntType) }) : null;
    const dofRT = new T.WebGLRenderTarget(pw, ph, half), acc = new T.WebGLRenderTarget(pw, ph, half), dn = [], up = []; for (let i = 0, w = pw, h = ph; i < 6; i++) { w = Math.max(2, w >> 1); h = Math.max(2, h >> 1); dn.push(new T.WebGLRenderTarget(w, h, half)); up.push(new T.WebGLRenderTarget(w, h, half)); }
    const qs = new T.Scene(), qc = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1), qm = new T.Mesh(new T.PlaneGeometry(2, 2)); qm.frustumCulled = false; qs.add(qm);
    const fx = {}; for (const [k, f] of Object.entries(FX)) fx[k] = new T.ShaderMaterial({ vertexShader: QUAD, fragmentShader: f, depthTest: false, depthWrite: false, uniforms: {}, ...(k === 'add' ? { blending: T.CustomBlending, blendEquation: T.AddEquation, blendSrc: T.OneFactor, blendDst: T.OneFactor } : { blending: T.NoBlending }) });
    const blit = (k, u, to, clear = true) => { const m = fx[k]; for (const n in u) (m.uniforms[n] ??= { value: null }).value = u[n]; qm.material = m; R.setRenderTarget(to); R.autoClear = clear; R.render(qs, qc); R.autoClear = true; };

    // ---------- words: drawn over the finished picture, so the light never washes them out
    const tcv = document.createElement('canvas'); tcv.width = pw; tcv.height = ph; const tg = tcv.getContext('2d'), tTex = new T.CanvasTexture(tcv); tTex.premultiplyAlpha = true; tTex.colorSpace = T.NoColorSpace; tTex.generateMipmaps = false; tTex.minFilter = T.LinearFilter;
    const FONT = pick.font || '"Avenir Next","Helvetica Neue","Segoe UI",Inter,Roboto,Arial,sans-serif'; D.wordBoxes = [];
    function drawWords(t) { D.wordBoxes = []; const on = film.words.filter((w) => t >= w.t && t <= w.out); tg.setTransform(1, 0, 0, 1, 0, 0); tg.clearRect(0, 0, pw, ph); if (!on.length) return false;
      tg.setTransform(pw / W, 0, 0, ph / H, 0, 0); const S = Math.min(W, H) / 1080;
      for (const w of on) { const lines = String(w.text).split('\n'), o = EASE.in(cl((t - (w.out - .22)) / .22)); let px = w.size * S; tg.textBaseline = 'alphabetic'; tg.textAlign = 'center'; const font = () => { tg.font = `${w.weight || 600} ${px}px ${FONT}`; tg.letterSpacing = (w.track ?? -.025) * px + 'px'; }; font();
        const widest = Math.max(...lines.map((l) => tg.measureText(l.replace(/\*/g, '')).width)); if (widest > W * .80) { px *= W * .80 / widest; font(); }
        lines.forEach((ln, i) => { const raw = ln.replace(/\*/g, ''), lh = px * 1.12, base = H * w.y + px * .8 + i * lh, p = w.still ? 1 : 1 - (1 - cl((t - w.t - i * .09) / .55)) ** 4, wd = tg.measureText(raw).width; D.wordBoxes.push([(W - wd) / 2, base - px * .8, wd, px]); if (p <= 0) return;
          tg.save(); tg.globalAlpha = (1 - o) * Math.min(1, p * 1.6); tg.beginPath(); tg.rect(0, base - lh * .92, W, lh * 1.24); tg.clip(); let x = (W - wd) / 2; const y = base + (1 - p) * lh * .9 - o * 10; tg.textAlign = 'left';
          ln.split('*').forEach((s, k) => { if (!s) return; tg.fillStyle = k % 2 ? (w.accent || L.accent || L.key) : (w.color || '#f7f4ee'); tg.fillText(s, x, y); x += tg.measureText(s).width; }); tg.restore(); }); }
      tTex.needsUpdate = true; return true; }

    // ---------- 3D set
    let scene, cam, key, rim, hemi, dome, ctx2, src2, cTex; const contacts = [], beams = [];
    if (is3) {
      scene = D.scene = new T.Scene(); cam = D.camera = new T.PerspectiveCamera(30, W / H, .05, 120); scene.fog = new T.FogExp2(L.backdrop, L.haze ?? .035);
      dome = new T.Mesh(new T.SphereGeometry(60, 32, 24), new T.ShaderMaterial({ side: T.BackSide, depthWrite: false, fog: false, uniforms: { a: { value: C(L.backdrop) }, b: { value: C(L.top) }, g: { value: 1 } }, vertexShader: 'varying vec3 p; void main(){ p=normalize(position); gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }', fragmentShader: 'varying vec3 p; uniform vec3 a,b; uniform float g; void main(){ gl_FragColor=vec4(mix(a,b,smoothstep(-.02,.55,p.y))*g,1.); }' })); dome.renderOrder = -10; scene.add(dome);
      key = D.key = new T.SpotLight(L.key, 1, 0, L.angle, .85, 0); key.castShadow = true; key.shadow.mapSize.set(2048, 2048); key.shadow.radius = L.soft ?? 5; key.shadow.bias = -.0004; key.shadow.normalBias = .02; key.shadow.camera.near = .5; key.shadow.camera.far = 40; scene.add(key, key.target);
      if (L.gobo) { const c = document.createElement('canvas'); c.width = c.height = 512; const g = c.getContext('2d'); g.fillStyle = '#0a0a0a'; g.fillRect(0, 0, 512, 512); g.filter = 'blur(7px)'; g.fillStyle = '#fff'; for (const x of [84, 262]) for (const y of [52, 196, 340]) g.fillRect(x, y, 164, 130); const m = new T.CanvasTexture(c); m.colorSpace = T.SRGBColorSpace; key.map = m; }
      rim = D.rim = new T.DirectionalLight(L.rim, 1); scene.add(rim, rim.target); hemi = D.fill = new T.HemisphereLight(L.fill, L.backdrop, 1); scene.add(hemi);
      // softboxes for reflections, so metal and glass have something to look at
      const es = new T.Scene(), box = (c, p, pos, s) => { const m = new T.Mesh(new T.BoxGeometry(...s), new T.MeshBasicMaterial({ color: C(c).multiplyScalar(p) })); m.position.set(...pos); es.add(m); }; es.background = C(L.backdrop).multiplyScalar(.5); box(L.key, 9, [L.from[0] * 1.2, 5, L.from[2] * 1.2], [3, .2, 3]); box(L.rim, 5, [-4, 1.5, -5], [.2, 5, 2.4]); box(L.fill, 3, [5.5, 1, 1], [.2, 4, 4]);
      const pm = new T.PMREMGenerator(R); scene.environment = pm.fromScene(es, .03).texture; scene.environmentIntensity = L.env;

      D.mat = (color = '#cfc8bd', o = {}) => { const { rough = .6, metal = 0, glow = 0, ...rest } = o; return new T.MeshPhysicalMaterial({ color: C(color), roughness: rough, metalness: metal, ...(glow ? { emissive: C(o.glowColor || color), emissiveIntensity: glow } : {}), ...Object.fromEntries(Object.entries(rest).filter(([k]) => k !== 'glowColor')) }); };
      D.glow = (color = '#ffd9a0', power = 4) => { const m = new T.MeshBasicMaterial({ color: C(color).multiplyScalar(power), fog: false }); m.power = (p, c = color) => { m.color.copy(C(c)).multiplyScalar(Math.max(0, p)); }; return m; };
      D.add = (geo, mat, pos = [0, 0, 0], parent = scene) => { const m = new T.Mesh(geo, typeof mat === 'string' ? D.mat(mat) : mat); m.position.set(...pos); m.castShadow = !m.material.isMeshBasicMaterial; m.receiveShadow = m.castShadow; (parent.isObject3D ? parent : scene).add(m); return m; };
      D.group = (pos = [0, 0, 0], parent = scene) => { const g = new T.Group(); g.position.set(...pos); parent.add(g); return g; };
      D.box = (w, h, d, r = .06, s = 4) => { r = Math.min(r, w / 2, h / 2, d / 2); s = s * 2 + 1; const g = new T.BoxGeometry(1, 1, 1, s, s, s).toNonIndexed(), p = g.attributes.position.array, n = g.attributes.normal.array, b = [w / 2 - r, h / 2 - r, d / 2 - r], q = .5 / s, v = new T.Vector3(); for (let i = 0; i < p.length; i += 3) { const sg = [0, 1, 2].map((j) => Math.sign(p[i + j])); v.set(p[i] - sg[0] * q, p[i + 1] - sg[1] * q, p[i + 2] - sg[2] * q).normalize(); [v.x, v.y, v.z].forEach((c, j) => { p[i + j] = b[j] * sg[j] + c * r; n[i + j] = c; }); } return g; };
      D.lathe = (pts, seg = 72) => new T.LatheGeometry(new T.SplineCurve(pts.map((p) => new T.Vector2(...p))).getPoints(pts.length * 10), seg);
      D.turned = (pts, seg = 72) => new T.LatheGeometry(pts.map((p) => new T.Vector2(...p)), seg);
      D.tube = (pts, r = .04, seg = 80) => new T.TubeGeometry(new T.CatmullRomCurve3(pts.map(V)), seg, r, 14);
      D.plate = (shape, depth = .08, bevel = .015) => { const s = Array.isArray(shape) ? new T.Shape(shape.map((p) => new T.Vector2(...p))) : shape, g = new T.ExtrudeGeometry(s, { depth: Math.max(.001, depth - 2 * bevel), bevelThickness: bevel, bevelSize: bevel, bevelOffset: -bevel, bevelSegments: 4, curveSegments: 40 }); g.translate(0, 0, -(depth - 2 * bevel) / 2); return g; };
      D.floor = (color = L.floor || L.backdrop, o = {}) => { const m = D.add(new T.CircleGeometry(50, 64), D.mat(color, { rough: .85, ...o }), [0, o.y || 0, 0]); m.rotation.x = -Math.PI / 2; m.castShadow = false; return m; };
      // a soft dark patch where a thing meets the ground; fades as it lifts off
      const blob = (() => { const c = document.createElement('canvas'); c.width = c.height = 128; const g = c.getContext('2d'), r = g.createRadialGradient(64, 64, 2, 64, 64, 64); r.addColorStop(0, 'rgba(0,0,0,1)'); r.addColorStop(.45, 'rgba(0,0,0,.55)'); r.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = r; g.fillRect(0, 0, 128, 128); return new T.CanvasTexture(c); })();
      D.contact = (obj, r = .6, floorY = 0, dark = .7, base = 0) => { const m = new T.Mesh(new T.PlaneGeometry(1, 1), new T.MeshBasicMaterial({ map: blob, color: 0, transparent: true, depthWrite: false })); m.rotation.x = -Math.PI / 2; m.renderOrder = 1; scene.add(m); contacts.push({ m, obj, r, floorY, dark, base }); return m; };
      // light you can see in the air: from a lamp or a window down to a spot
      D.beam = (from, to, r0 = .15, r1 = 1.1, color = L.key, power = .16) => { const m = new T.Mesh(new T.CylinderGeometry(1, 1, 1, 64, 1, true), new T.ShaderMaterial({ transparent: true, depthWrite: false, side: T.DoubleSide, blending: T.AdditiveBlending, uniforms: { c: { value: C(color) }, p: { value: power }, r: { value: new T.Vector2(r0, r1) } }, vertexShader: 'uniform vec2 r; varying float h; varying vec3 n,e; void main(){ h=uv.y; vec3 q=position; q.xz*=mix(r.y,r.x,h); vec4 m=modelViewMatrix*vec4(q,1.); e=normalize(-m.xyz); n=normalize(normalMatrix*vec3(position.x,0.,position.z)); gl_Position=projectionMatrix*m; }', fragmentShader: 'uniform vec3 c; uniform float p; varying float h; varying vec3 n,e; void main(){ float f=pow(abs(dot(normalize(n),normalize(e))),2.2); gl_FragColor=vec4(c*p*f*pow(clamp(h,0.,1.),1.3)*smoothstep(0.,.08,1.04-h),1.); }' })); m.frustumCulled = false; scene.add(m); m.aim = (a, b) => { a = V(a); b = V(b); m.position.copy(a).add(b).multiplyScalar(.5); m.scale.set(1, a.distanceTo(b), 1); m.quaternion.setFromUnitVectors(new T.Vector3(0, 1, 0), a.clone().sub(b).normalize()); }; m.power = (p) => { m.material.uniforms.p.value = p; }; m.aim(from, to); return m; };
      // specks in the air, drifting; they show the light and give the camera something to pass
      D.dust = (n = 90, size = [5, 3.4, 5], at = [0, 1.5, 0], color = L.key, power = .8) => { const g = new T.BufferGeometry(), p = new Float32Array(n * 3), s = new Float32Array(n); for (let i = 0; i < n; i++) { for (let j = 0; j < 3; j++) p[i * 3 + j] = at[j] + (D.rnd(i * 3 + j + 7) - .5) * size[j]; s[i] = D.rnd(i + 900); } g.setAttribute('position', new T.BufferAttribute(p, 3)); g.setAttribute('s', new T.BufferAttribute(s, 1));
        const m = new T.Points(g, new T.ShaderMaterial({ transparent: true, depthWrite: false, blending: T.AdditiveBlending, uniforms: { t: { value: 0 }, c: { value: C(color) }, p: { value: power }, h: { value: ph } }, vertexShader: 'attribute float s; uniform float t,h; varying float a; void main(){ vec3 q=position+vec3(sin(t*.31+s*40.),sin(t*.23+s*71.)+t*.05*(s-.3),cos(t*.27+s*93.))*.22; a=(.25+.75*s)*(.6+.4*sin(t*1.1+s*60.)); vec4 m=modelViewMatrix*vec4(q,1.); gl_PointSize=h*.011*(.35+s)/-m.z*3.; gl_Position=projectionMatrix*m; }', fragmentShader: 'uniform vec3 c; uniform float p; varying float a; void main(){ float d=length(gl_PointCoord-.5); gl_FragColor=vec4(c*p*a*smoothstep(.5,.05,d),1.); }' })); m.frustumCulled = false; scene.add(m); m.tick = (t) => { m.material.uniforms.t.value = t; }; beams.push(m); return m; };
    } else {
      src2 = document.createElement('canvas'); src2.width = pw; src2.height = ph; ctx2 = D.g = src2.getContext('2d'); cTex = new T.CanvasTexture(src2); cTex.colorSpace = T.SRGBColorSpace; cTex.generateMipmaps = false; cTex.minFilter = T.LinearFilter;
      let cs = { pos: [W / 2, H / 2], zoom: 1, roll: 0 }; const A = L.from, al = Math.hypot(A[0], A[1]) || 1; D.lightDir = [A[0] / al, -A[1] / al]; D._cam2 = (c) => { cs = c; };
      // depth 1 = the hero's plane. Less than 1 sits further back and moves less; more than 1 is closer and moves more.
      D.layer = (depth, fn, o = {}) => { const g = ctx2; g.save(); g.translate(W / 2, H / 2); g.rotate(cs.roll || 0); const z = 1 + (cs.zoom - 1) * depth; g.scale(z, z); g.translate(-W / 2 - (cs.pos[0] - W / 2) * depth, -H / 2 - (cs.pos[1] - H / 2) * depth); if (o.blur) g.filter = `blur(${o.blur * pw / W}px)`; if (o.alpha !== undefined) g.globalAlpha *= o.alpha; fn(g); g.restore(); };
      D.toScreen = ([x, y]) => { const a = cs.roll || 0, dx = (x - cs.pos[0]) * cs.zoom, dy = (y - cs.pos[1]) * cs.zoom; return [(W / 2 + dx * Math.cos(a) - dy * Math.sin(a)) / W, (H / 2 + dx * Math.sin(a) + dy * Math.cos(a)) / H]; };
      // a shape with a lit side, a shaded side and a thin edge of light. r = rough size of the shape, [x,y] its middle
      D.solid = (path, color, { x, y, r, shade = .55, rim = .5, glow = 0 }) => { const g = ctx2, [lx, ly] = D.lightDir, gr = g.createLinearGradient(x + lx * r, y + ly * r, x - lx * r, y - ly * r); gr.addColorStop(0, mix(color, '#ffffff', .22)); gr.addColorStop(.42, color); gr.addColorStop(1, mix(color, L.top, shade)); g.save(); if (glow) { g.shadowColor = color; g.shadowBlur = glow * pw / W; } g.fillStyle = gr; g.fill(path); g.restore(); if (rim) { g.save(); g.clip(path); g.lineWidth = r * .07; const e = g.createLinearGradient(x + lx * r, y + ly * r, x, y); e.addColorStop(0, L.key); e.addColorStop(.8, L.key + '00'); g.strokeStyle = e; g.globalAlpha *= rim; g.stroke(path); g.restore(); } };
      D.shadow = (x, y, rx, ry = rx * .22, a = .5) => { const g = ctx2; g.save(); g.translate(x, y); g.scale(1, ry / rx); const q = g.createRadialGradient(0, 0, 0, 0, 0, rx); q.addColorStop(0, `rgba(0,0,0,${a})`); q.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = q; g.fillRect(-rx, -rx, 2 * rx, 2 * rx); g.restore(); };
      D.path = (fn) => { const p = new Path2D(); fn(p); return p; };
    }

    const setup = () => spec.setup && spec.setup(D); D.built = Promise.resolve(setup());
    const tmp = is3 ? new T.Vector3() : null, where = (n) => { const m = marks[n]; if (!m) throw Error(`no mark called "${n}". Name it in setup with D.mark('${n}', thing)`); if (typeof m === 'function') return m(); if (m.isObject3D) { const b = new T.Box3().setFromObject(m); return b.isEmpty() ? m.getWorldPosition(tmp).toArray() : b.getCenter(tmp).toArray(); } return m; };
    const blend = (list, t, k) => { const w = film.who(list, t, k); if (!w) return null; const b = where(w.on); return w.from === w.on ? b : mix(where(w.from), b, w.k); };
    let focusUV = [.5, .5], focusP = null;
    const camAt = (t, f) => { const c = film.cam, o = { pos: c.pos?.(t), from: c.from?.(t), wide: c.wide?.(t), fov: c.fov?.(t), zoom: c.zoom?.(t) ?? 1, roll: c.roll?.(t) || 0, look: c.look?.(t) || (c.lookMarks && blend(c.lookMarks, t, 'v')) || f }; return o; };

    function pose(t) {                                                                         // put everything where it belongs at time t
      const m = film.at(t); D.t = t;
      if (is3) {
        spec.draw && spec.draw(t, m, D); scene.updateMatrixWorld(true); const f = blend(film.focus, t, 'on') || [0, 1, 0]; focusP = f; const c = camAt(t, f);
        const lk = c.look || f; cam.fov = c.fov || 30; if (!c.pos) { const d = c.from || [0, .18, 1], l = Math.hypot(...d) || 1, r = (c.wide || 3) / 2 / (Math.tan(cam.fov * Math.PI / 360) * W / H); c.pos = lk.map((v, i) => v + d[i] / l * r); } cam.position.set(...c.pos); cam.up.set(0, 1, 0); cam.lookAt(...lk); cam.rotateZ(c.roll); cam.updateProjectionMatrix(); cam.updateMatrixWorld(true);
        const u = new T.Vector3(...f).project(cam); focusUV = [u.x / 2 + .5, .5 - u.y / 2];
        const k = L.keyP * (m['light.key'] ?? 1), from = film.fns['light.from']?.(t) || L.from; key.position.set(f[0] + from[0], f[1] + from[1], f[2] + from[2]); key.target.position.set(...f); key.intensity = k; key.angle = m['light.angle'] ?? L.angle; if (film.fns['light.color']) key.color.set(m['light.color']);
        rim.position.set(f[0] - from[0] * .8, f[1] + 2.6, f[2] - 4.2); rim.target.position.set(...f); rim.intensity = L.rimP * (m['light.rim'] ?? 1); hemi.intensity = L.fillP * (m['light.fill'] ?? 1); scene.environmentIntensity = L.env * (m['light.fill'] ?? 1); dome.position.copy(cam.position); dome.material.uniforms.g.value = m['light.backdrop'] ?? 1; scene.fog.color.copy(C(L.backdrop)).multiplyScalar(m['light.backdrop'] ?? 1);
        for (const q of contacts) { const b = new T.Box3().setFromObject(q.obj), h = Math.max(0, b.min.y - q.floorY - q.base), s = q.r * 2 * (1 + h * .6); q.m.position.set((b.min.x + b.max.x) / 2, q.floorY + .004, (b.min.z + b.max.z) / 2); q.m.scale.set(s, s, 1); q.m.material.opacity = q.dark / (1 + h * 5); }
        for (const b of beams) b.tick && b.tick(t); scene.updateMatrixWorld(true);
      } else {
        ctx2.setTransform(pw / W, 0, 0, ph / H, 0, 0); ctx2.globalAlpha = 1; ctx2.filter = 'none'; const f0 = film.focus.length && Object.keys(marks).length ? blend(film.focus, t, 'on') : [W / 2, H / 2], c = camAt(t, f0); D._cam2({ pos: c.pos || (c.look ?? f0), zoom: c.zoom, roll: c.roll });
        const g = ctx2.createLinearGradient(0, 0, 0, H); g.addColorStop(0, mix('#000000', L.top, cl(m['light.backdrop'] ?? 1))); g.addColorStop(1, mix('#000000', L.backdrop, cl(m['light.backdrop'] ?? 1))); ctx2.fillStyle = g; ctx2.fillRect(0, 0, W, H);
        ctx2.save(); spec.draw(t, m, D); ctx2.restore(); const f = film.focus.length ? blend(film.focus, t, 'on') : f0; focusP = f; focusUV = D.toScreen(f); cTex.needsUpdate = true;
      }
      return m;
    }
    // does anything move far enough during one shutter to smear? then average several moments, as a film camera does
    const moving = (t, sh) => film.segs.some((s) => s.kind === 'move' && t + sh > s.a && t - sh < s.b && MOTION.dist(film.fns[s.name](t - sh / 2), film.fns[s.name](t + sh / 2)) > .006 * Math.max(1e-6, MOTION.dist(film.fns[s.name](s.a), film.fns[s.name](s.b))));
    D.seek = (t, { blur = 1, words = true } = {}) => {
      t = cl(t, 0, film.dur - 1e-4); const sh = .5 / film.fps, n = blur > 1 && moving(t, sh) ? blur : 1; let m; blit('add', { a: null, k: 0, lift: 0 }, acc);
      for (let i = 0; i < n; i++) { const tt = cl(n > 1 ? t + ((i + .5) / n - .5) * sh : t, 0, film.dur); m = pose(tt); let s;
        if (is3) { R.setRenderTarget(sceneRT); R.render(scene, cam); s = sceneRT.texture; const ap = spec.lens?.blur ?? L.blur ?? .5; if (ap > 0) { const foc = cam.position.distanceTo(new T.Vector3(...focusP)); blit('dof', { a: s, d: sceneRT.depthTexture, px: new T.Vector2(1 / pw, 1 / ph), near: cam.near, far: cam.far, foc, ap: ap * 2.2, maxr: ph * .011 }, dofRT); s = dofRT.texture; } }
        else s = cTex;
        blit('add', { a: s, k: 1 / n, lift: is3 ? 0 : .5 }, acc, false); }
      let a = acc.texture; dn.forEach((r, i) => { const w = i ? dn[i - 1] : acc; blit('down', { a, px: new T.Vector2(1 / w.width, 1 / w.height), th: i ? 0 : (is3 ? 1.05 : .95) }, r); a = r.texture; });
      for (let i = dn.length - 2; i >= 0; i--) { blit('up', { a, b: dn[i].texture, px: new T.Vector2(1 / dn[i + 1].width, 1 / dn[i + 1].height), k: .9 }, up[i]); a = up[i].texture; }
      const hasT = words && drawWords(t); const G = spec.lens || {};
      blit('print', { a: acc.texture, b: a, txt: tTex, f: new T.Vector2(focusUV[0], 1 - focusUV[1]), asp: W / H, bl: (G.bloom ?? .5) * (is3 ? .42 : .30), ex: (G.exposure ?? 1) * (m['light.exposure'] ?? 1), edge: (L.edge ?? .5), rad: (L.radius ?? .30) * Math.min(1, W / H * 1.35), gr: G.grain ?? .028, seed: Math.round(t * film.fps) % 97 / 97, sat: G.saturation ?? 1.06, vig: G.vignette ?? .42, film: is3 ? 1 : 0, hasT: hasT ? 1 : 0, sh: C(L.shadowTint || L.fill).multiplyScalar(is3 ? .035 : .015) }, null);
      return { focus: focusUV.slice(), n };
    };
    // the box a mark fills on screen, as shares of the frame (for the checker)
    D.boxOf = (n) => { const m = marks[n]; if (!is3 && m && m[2]) { const [x, y, w, h] = m, p = [[-1, -1], [1, -1], [-1, 1], [1, 1]].map(([i, j]) => D.toScreen([x + i * w / 2, y + j * h / 2])), X = p.map((q) => q[0]), Y = p.map((q) => q[1]), x0 = Math.min(...X), y0 = Math.min(...Y); return [x0, y0, Math.max(...X) - x0, Math.max(...Y) - y0]; } if (!is3 || !m?.isObject3D) return null; const b = new T.Box3().setFromObject(m); if (b.isEmpty()) return null; let x0 = 9, x1 = -9, y0 = 9, y1 = -9; for (let i = 0; i < 8; i++) { const v = new T.Vector3(i & 1 ? b.max.x : b.min.x, i & 2 ? b.max.y : b.min.y, i & 4 ? b.max.z : b.min.z).project(cam); x0 = Math.min(x0, v.x); x1 = Math.max(x1, v.x); y0 = Math.min(y0, v.y); y1 = Math.max(y1, v.y); } return [(x0 + 1) / 2, (1 - y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2]; };
    D.marks = marks; D.scaleTo = null; return D;
  }
  window.STAGE = { open, LIGHTS };
})();
