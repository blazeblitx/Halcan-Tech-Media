// The two paths in falcon.html are both the static mark and the extrusion outlines.
(() => {
  const art = document.querySelector('.art');
  if (!art) return;
  const T = window.THREE;
  const stage = art.querySelector('.falcon');
  const crest = stage.querySelector('.crest');
  const canvas = stage.querySelector('canvas');
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  const toggle = art.querySelector('.motion');
  let paused = motion.matches, visible = true, drag, previous, frame;
  let time = 0, pitch = 0, yaw = 0, velocity = 0;

  function solid(path) {
    const shape = new T.Shape();
    const methods = {M: 'moveTo', L: 'lineTo', Q: 'quadraticCurveTo', C: 'bezierCurveTo', Z: 'closePath'};
    for (const command of path.getAttribute('d').match(/[MLQCZ][\d\s.]*/g)) {
      const coordinates = (command.match(/[\d.]+/g) || []).map((v,i) =>
        i % 2 ? (174 - Number(v)) / 100 : (Number(v) - 232) / 100);
      shape[methods[command[0]]](...coordinates);
    }
    return new T.ExtrudeGeometry(shape, {
      depth: .093, bevelThickness: .019, bevelSize: .011, bevelSegments: 6, curveSegments: 28
    }).translate(0, 0, -.0465);
  }

  function webgl() {
    const gl = canvas.getContext('webgl2', {antialias: true, alpha: true}) ||
               canvas.getContext('webgl', {antialias: true, alpha: true});
    if (!gl || !T) return null;
    const renderer = new T.WebGLRenderer({canvas, context: gl, alpha: true, antialias: true});
    const scene = new T.Scene();
    const camera = new T.OrthographicCamera(-1, 1, 1, -1, .1, 10);
    camera.position.z = 4;
    const logo = new T.Group();
    scene.add(logo);
    const light = {value: 0}, finish = {value: 0};
    crest.querySelectorAll('path').forEach((path, i) => {
      const material = new T.ShaderMaterial({
        uniforms: {light, finish, lower: {value: i}},
        vertexShader: `
          varying vec3 p, n, obj;
          varying float faceNormal;
          void main(){
            vec4 v = modelViewMatrix * vec4(position, 1.);
            p = v.xyz;
            obj = position;
            n = normalize(normalMatrix * normal);
            faceNormal = abs(normal.z);
            gl_Position = projectionMatrix * v;
          }`,
        fragmentShader: `
          varying vec3 p, n, obj;
          varying float faceNormal;
          uniform float lower, finish, light;
          float spec(float distance, float size) {
            return exp(-distance * distance / (size * size));
          }
          void main() {
            vec3 N = normalize(n);
            vec3 R = reflect(normalize(vec3(p.xy * .13,-1.)),N);
            float angle = .34 * R.x + .38 * R.y;
            float u = .5 + .49 * obj.x + .05 * obj.y;
            float band = p.y - .46*p.x + angle + .12 * sin(light * .8);
            float l = .53 + .19*sin(band*5.) + .35*spec(band-.15,.17)
                      + .18*spec(band+.31,.1) - .18*spec(band+.08,.085);
            vec3 silver = mix(vec3(.26,.35,.57),vec3(1.),l);
            vec3 blue = mix(vec3(.005,.022,.24),vec3(.02,.23,1.0),smoothstep(.29,.6,u));
            blue = mix(blue,vec3(.02,.93,1.),smoothstep(.53,.96,u));
            blue += vec3(.035,.1,.18)*sin(band*5.+1.);
            vec3 face = mix(silver,blue,max(lower,step(.5,finish)));
            face += vec3(.44,.6,.83)*spec(p.x-.47*p.y+angle-.96*sin(light*.71),.13);
            float wall = faceNormal;
            float top = smoothstep(-.5,.8,N.y);
            vec3 sides = mix(vec3(.015,.045,.16),vec3(.33,.55,.95),top);
            sides += vec3(.42,.58,.9)*spec(wall-.64,.17);
            sides += vec3(.5,.56,.8)*spec(R.y-.75,.18);
            vec3 metal = mix(sides,face,smoothstep(.76,.97,wall));
            float bevel = smoothstep(.0464,.054,abs(obj.z))*(1.-smoothstep(.064,.0655,abs(obj.z)));
            if (finish > 1.5) {
              metal = mix(vec3(.025,.07,.17),mix(vec3(.42,.78,1.),vec3(.08,.36,1.),lower),bevel);
              metal += vec3(.025,.06,.12)*l;
            }
            gl_FragColor=vec4(metal,1.);
          }`
      });
      logo.add(new T.Mesh(solid(path), material));
    });
    function resize() {
      const w = Math.max(1, stage.clientWidth), h = Math.max(1, stage.clientHeight);
      const scale = Math.min(w / 2.56, h / 1.66);
      const x = w / (2 * scale), y = h / (2 * scale);
      renderer.setPixelRatio(Math.min(2, window.devicePixelRatio, 1480 / w));
      renderer.setSize(w, h, false);
      Object.assign(camera, {left: -x, right: x, top: y, bottom: -y});
      camera.updateProjectionMatrix();
    }
    resize();
    new ResizeObserver(() => {resize(); schedule()}).observe(stage);
    canvas.addEventListener('webglcontextlost', () => {crest.style.display = ''; canvas.hidden = true});
    canvas.addEventListener('webglcontextrestored', () => {
      crest.style.display = 'none'; canvas.hidden = false; schedule();
    });
    canvas.hidden = false;
    crest.style.display = 'none';
    return (x,y,t) => {
      finish.value = ['chrome','cobalt','outline'].indexOf(art.dataset.finish);
      light.value = t;
      logo.rotation.set(x, y, 0, 'YXZ');
      logo.position.y = .027 * Math.sin(.92 * t);
      renderer.render(scene, camera);
    };
  }
  let render;
  try {render = webgl()} catch (error) {console.warn('Using vector falcon', error)}
  if (!render) {
    render = (x,y) => {
      crest.style.transform = 'perspective(900px) rotateY(' + y + 'rad) rotateX(' + x + 'rad)';
    };
  }

  function schedule() {
    if (!frame && visible && !document.hidden) frame = requestAnimationFrame(draw);
  }
  function draw(timestamp) {
    frame = 0;
    const dt = Math.min(.05, (timestamp - (previous || timestamp)) / 1000);
    previous = timestamp;
    if (!paused && !drag) {
      time += dt;
      yaw += velocity * dt;
      velocity *= Math.exp(-5 * dt);
    }
    render(pitch + .128 * Math.sin(time*.88), yaw + .36 * Math.sin(time*.68), time);
    if (!paused && !drag) schedule();
  }
  function setPaused(value) {
    paused = value;
    velocity = 0;
    const label = paused ? 'Play animation' : 'Pause animation';
    toggle.title = label;
    toggle.setAttribute('aria-label', label);
    toggle.querySelector('path').setAttribute('d', paused ? 'M7 4l12 8-12 8z' : 'M8 5v14M16 5v14');
    schedule();
  }
  function reset() {
    pitch = yaw = time = velocity = 0;
    schedule();
  }
  stage.tabIndex = 0;
  stage.setAttribute('role','group');
  stage.setAttribute('aria-label','Halcan falcon. Drag or use arrow keys to rotate. Space toggles animation. Home resets the view.');
  stage.addEventListener('pointerdown', e => {
    if (e.button !== 0 || drag) return;
    stage.setPointerCapture(e.pointerId);
    velocity = 0;
    drag = e;
  });
  stage.addEventListener('pointermove', e => {
    if (drag?.pointerId !== e.pointerId) return;
    const diff = (e.clientX - drag.clientX) * 5.6 / stage.clientWidth;
    yaw += diff;
    pitch = Math.max(-1.18, Math.min(1.18, pitch + (e.clientY - drag.clientY)*.008));
    velocity = Math.max(-5, Math.min(5, diff * 1000 / Math.max(8, e.timeStamp - drag.timeStamp)));
    drag = e;
    schedule();
  });
  stage.addEventListener('lostpointercapture', e => {
    if (drag?.pointerId !== e.pointerId) return;
    if (e.timeStamp - drag.timeStamp > 75) velocity = 0;
    drag = null;
    schedule();
  });
  stage.addEventListener('keydown', e => {
    if (e.altKey || e.metaKey || e.ctrlKey) return;
    switch(e.key) {
      case 'ArrowLeft': yaw -= Math.PI/8; break;
      case 'ArrowRight': yaw += Math.PI/8; break;
      case 'ArrowUp': pitch -= Math.PI/12; break;
      case 'ArrowDown': pitch += Math.PI/12; break;
      case ' ': setPaused(!paused); break;
      case 'Home': reset(); break;
      default: return;
    }
    e.preventDefault();
    velocity = 0;
    schedule();
  });
  art.addEventListener('finishchange', schedule);
  toggle.addEventListener('click', () => setPaused(!paused));
  art.querySelector('.reset-art').addEventListener('click', reset);
  document.addEventListener('visibilitychange', schedule);
  motion.addEventListener('change', () => setPaused(motion.matches));
  new IntersectionObserver(entries => {
    visible = entries[0].isIntersecting;
    schedule();
  }).observe(art);
  art.querySelector('.art-tools').hidden = false;
  setPaused(paused);
})();
