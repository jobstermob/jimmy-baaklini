// Orthographic projection, with land sampled from the public-domain Natural Earth 1:110m coastline.
(() => {
  const canvas = document.querySelector('#globe');
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  const width = 690, height = 550, cx = 341, cy = 273, radius = 220;
  const radians = Math.PI / 180;
  const landBits = atob('//////j///H//3/4n///H/xH/v//4P/B////B/4/8P///wP8/wD/////ACD+Af7///8fAIBQAP7///9/AAAABwD+//7/PwAAAAwAAOjP//8BAAAACAAAAC/+/wMAAAAABgAAAASIhAEAAAAAQAAAAAAAAAAAAAAAAAABAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAMAAAAAAAAAAAAAAAAAAAAAAADgAAAAAAAAAAAAAAAAAAAAAAIABAAAAAAAAAAAAAAAAAAAAAACAAwAAAAAAACAAAAAAAAAAAAAAAPABAAAAAAAAAAAAAAAAAAAAAAAAwAMAAAAAAAAAAAAAAABAAAAAAAAA4AMAAAAAAAAAAAAAAACAAQAAAAAAAB4AAAAAAAAAAAAAAAAIwAAAAAAAAAAfAAAAAAAAAAAAAAAAMAAGAAAAAAAA+AEAAAAAAAAAAAAAAAAIgAIAAAAAAAD4AQAAAAAAAAAAAAAAAAAAGAAAAAAAAMB/AAAAAAAAAAAAAAAAgA8ADAAAAAAAAMB/AAAAAAAAAAAAAAAAAH4ACAAAAAAAAAD8DwAAAAAQAAAAAAAABuAfAAEAAAAAAAAA/g8AAAAA+AAAAAAAAH7wPwAAAAAAAAAAAPh/AAAAAMAfAAAAAADAv/8HAAAAAAAAAAAA/j8AAAAA4A8AAAAAAOD//wcAAAAAAAAAAAD8/wAAAADgfwAAAAAAgP//PwAAAAAAAAAAAMD/DwAAAAD+DwAAAAAA8P//DwAAAAAAAAAAAOD/BwAAAAD+DwAAAAAA8P//DwAAAAAAAAAAAID/PwAAAAD4/3AAAAAAgP//fwAAAAAAAAAAAAD4/x8AAACA/x8OAAAAAPD//w8AAAAAAAAAAAAA/P8PAAAAwP8PDwAAAADg//8HEAAAAAAAAAAAAPz/PwAAAMD/HxwAAAAAAP7/DwAAAAAAAAAAAADg//8AAAAA/v/hAQAAAACA/z8AAAwAAAAAAAAAAP//PwAAAMD//zgAAAAAAOB/DgAAAAAAAAAAAADg//8fAAAA4P//OAAAAAAAwB8GAAAAAAAAAAAAAPD//x8AAADA//9hAAAAAAAAPQQAAAAAAAAAAAAA4P///wAAAAD//wMBAAAAAADAMQAAAAAAAAAAAAAA////DwAAAPD/PwAAAAAAAAAAACAAAAAAAAAAAADw////AQAAAP//AwAAAAAAAAYgAgIAAAAAAAAAAAD+//9/AAAAwP//AAAAAADgAQB+QAAAAAAAAAAAAMD///8fAAAA8P8/AAAAAAAsACC/CAAAAAAAAAAAAOD///8DAAAA+P8fAAAAAIABHOAPAQAAAAAAAAAAAOD///8AAAAA/v8fAAAAAMDxzPmDAAAAAAAAAAAAAPD//x8AAAAA//8/AAAAAODwDEwAAAAAAAAAAAAAAOD//wMAAAAA//9/AAAAAGD4hQQAAAAAAAAAAAAAAMD//wEAAAAA////AAAAAPD4qQAAAAAAAAAAAAAAAMD//wAAAAAA/v//AwAAANjwAQAAAAAAAAAAAAAAAID//wAAAADA////AwAAAGbAAQAAAAAAAAAAAAAAAOD/HwAAAPzz////AwAAABjAAAAAAAAAAAAAAAAAAPT/AQAAgP//////AQAwAAIABwAAAAAAAAAAAAAAwP8fAAAA8P////8/AIAHQACEAAAAAAAAAAAAAAAABv8DAAAA//////8HADgAxIAOAAAAAAAAAAAAAAAw4AAAAAD8/////2EAwAEgD3AAAAAAAAAAAAAAAOABAAAAAPD/////HwCAB4A/YAAAAAAAAAAAAAAA8AMAAAAA8P/////7AIAHwD8gAAAAAAAAAAAAAAC/AAAAAADw////f/wA4AfoDxgAAAAAAAAAAAAA+A9EAgAAAP7////PfwD8gH+AAQAAAAAAIAAAAODjAAYAAADw////P/8H8A/+CQAAAAAAAEAAAADAh4MBAAAA4P///3//D+g//gMAAAAAAAAAAAAA4AN0AAAAAPD///+f/wf+//8PAAAAAAAAAAAAAPwAAAAAAAD+/////X/w////EwAAAAAAAAAAAPIDEAAAAADw////+0/+////HwAAAAAAAAAAAPoHWAAAAADw/////ff/////DwAAAAAAAAAAwP8AAwAAAAD+////n///////AQAAAAAAAACA/38MAAAAAOD///////////8BAAAAAAAAAID//wcAAAAA+P/3/f//////PwgAAAAAAAAA/P9/AAAAAID/j4H///////9wAAAAAAAAAP7//wEAAAAA/wGA//////8/egAAAAAAAMD//38AAAAAkB8A+P//////EAcAAAAAAID///8AAAAAeKDI//P/////DAMAAAAAAPD//x8AAACAD5H8H/////9hMAAAAAAAwP//fwAAAAAf8v2//////z0IAAAAAAD4//8/AAAA8MN94/j/////IQAAAAAA8P//PwAAAPBPP3D+/////3MAAAAAAPz//18AAADw+9Pj/////58AAAAAAPj///8AAAD4/+/j/////wcAAAAAgP////MAAOD/////////PwAAAACA////dQAA4P////////8LAAAAAP7//78AAGD/////////AwAAAAD///8fAADt////////PwgAAAD///cfAIDl////////AwMAAfD/f38AABzk//////8BBwAC+P+HHwAAwvn/////HzAAMPj/Bx8AAKL5/////w8EgOv/PzAAAICP//////8JwP//HxwYAPD9/////98D/v//YDAA4P7//////8n//7/DgQF3///////3//9j+Djg5/////+P///P+ADw5////3/8/6zhB+DH////Dx+4Hv8ABvj//xAAr8MfABD+zwAAdsMfAAB/CQBADT8ACB8CAJ78AUAwBABwfxAAAADgPwQQAID/QAgAcAMAACAAAAAAAAA=');
  const land = [];
  let bit = 0;
  for (let latitude = -87; latitude <= 87; latitude += 1.5) {
    const lat = latitude * radians;
    const count = Math.round(240 * Math.cos(lat));
    for (let j = 0; j < count; j++, bit++) {
      if (!(landBits.charCodeAt(bit >> 3) & (1 << (bit % 8)))) continue;
      const lon = (j / count * 360 - 180) * radians;
      land.push([Math.cos(lat) * Math.sin(lon), Math.sin(lat), Math.cos(lat) * Math.cos(lon)]);
    }
  }

  const container = canvas.closest('.direction-globe');
  const motion = matchMedia('(prefers-reduced-motion: no-preference)');
  let targetX = 0, targetY = 0, offsetX = 0, offsetY = 0, frame = 0;
  function draw() {
    frame = 0;
    const cssWidth = canvas.clientWidth;
    if (!cssWidth) return;
    const ratio = Math.min(devicePixelRatio || 1, 2) * cssWidth / width;
    const pixels = Math.round(width * ratio);
    if (canvas.width !== pixels) {
      canvas.width = pixels;
      canvas.height = Math.round(height * ratio);
    }
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.clearRect(0, 0, width, height);
    offsetX += (targetX-offsetX)*.14;
    offsetY += (targetY-offsetY)*.14;
    const lon = (31 + offsetX * 10) * radians, tilt = (25 + offsetY * 5) * radians;
    const sin = Math.sin(lon), cos = Math.cos(lon), st = Math.sin(tilt), ct = Math.cos(tilt);
    function project(x,y,z) {
      const forward = x*sin+z*cos;
      return [cx+radius*(x*cos-z*sin),cy-radius*(y*ct-forward*st),y*st+forward*ct];
    }
    function location(lat, lon) {
      const a=lat*radians, b=lon*radians;
      return project(Math.cos(a)*Math.sin(b),Math.sin(a),Math.cos(a)*Math.cos(b));
    }
    const fill=ctx.createRadialGradient(cx-98,cy-114,10,cx+20,cy+12,radius+12);
    fill.addColorStop(0,'#55505e');fill.addColorStop(.6,'#38353f');fill.addColorStop(1,'#252328');
    ctx.beginPath();ctx.arc(cx,cy,radius,0,2*Math.PI);ctx.fillStyle=fill;ctx.fill();
    ctx.lineWidth=.9;ctx.strokeStyle='#a99caf';ctx.stroke();
    function gridLine(points) {
      ctx.beginPath();let previous=false;
      for(const [x,y,z] of points) {
        if(z>0){if(previous)ctx.lineTo(x,y);else ctx.moveTo(x,y);}
        previous=z>0;
      }
      ctx.stroke();
    }
    ctx.strokeStyle='rgba(231,206,238,.23)';ctx.lineWidth=.65;
    for(let lat=-75;lat<=75;lat+=15){
      const line=[];for(let lon=-180;lon<=180;lon+=3)line.push(location(lat,lon));gridLine(line);
    }
    for(let lon=-180;lon<180;lon+=15){
      const line=[];for(let lat=-90;lat<=90;lat+=2)line.push(location(lat,lon));gridLine(line);
    }
    ctx.fillStyle='#d9cde2';ctx.beginPath();
    for(const point of land){
      const [x,y,z]=project(...point);
      if(z<0)continue;
      const r=.44+1.55*Math.sqrt(z);
      ctx.moveTo(x+r,y);ctx.arc(x,y,r,0,2*Math.PI);
    }
    ctx.fill();
    // Fixed callout positions keep the two nearby locations legible as the globe tilts.
    function pin(lat,lon,name,endX,endY,left,color){
      const [x,y]=location(lat,lon);
      const elbowX=endX+(left?20:-20);
      ctx.strokeStyle=color;ctx.lineWidth=1.8;ctx.beginPath();ctx.moveTo(x,y);
      ctx.lineTo(elbowX,endY);ctx.lineTo(endX,endY);ctx.stroke();
      ctx.fillStyle='#201e1f';ctx.beginPath();ctx.arc(x,y,6,0,2*Math.PI);ctx.fill();ctx.stroke();
      ctx.fillStyle=color;ctx.beginPath();ctx.arc(x,y,2.5,0,2*Math.PI);ctx.fill();
      const size=cssWidth<420?27:21;
      ctx.font='600 '+size+'px Arial, sans-serif';ctx.textBaseline='middle';
      const w=ctx.measureText(name).width+22;const boxX=left?endX-w:endX;
      ctx.fillStyle='#201e1f';ctx.fillRect(boxX,endY-size*.72,w,size*1.44);
      ctx.fillStyle=color;ctx.fillText(name,boxX+11,endY+1);
    }
    pin(33.89,35.5,'Lebanon',257,180,true,'#ffb4d0');
    pin(25.20,55.27,'Dubai',500,320,false,'#e2f1c9');
    canvas.parentElement.classList.add('ready');
    if(Math.abs(targetX-offsetX)+Math.abs(targetY-offsetY)>.003) schedule();
  }
  function schedule(){if(!frame)frame=requestAnimationFrame(draw);}
  container.addEventListener('pointermove',event=>{
    if(!motion.matches||event.pointerType!=='mouse'||document.body.classList.contains('reading')) return;
    const b=container.getBoundingClientRect();
    targetX=2*(event.clientX-b.left)/b.width-1;
    targetY=1-2*(event.clientY-b.top)/b.height;
    schedule();
  });
  function reset(){targetX=targetY=0;if(!motion.matches)offsetX=offsetY=0;schedule();}
  container.addEventListener('pointerleave',reset);
  motion.addEventListener('change',reset);
  new ResizeObserver(schedule).observe(canvas.parentElement);
  schedule();
})();
