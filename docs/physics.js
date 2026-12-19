// Independent live integration. No edits to the locked forecast or to the score.
function explore(p, times, degrees) {
  const [A,B,G,H,D,E] = p.coefficients;
  function derivative([a,b,u,v]) {
    const c=Math.cos(a-b), s=Math.sin(a-b), det=A*B-c*c;
    const R=-s*v*v-G*Math.sin(a)-D*u-E*(u-v);
    const T= s*u*u-H*Math.sin(b)+E*(u-v);
    return [u,v,(B*R-c*T)/det,(A*T-c*R)/det];
  }
  const advance = (q,k,dt) => q.map((x,i)=>x+k[i]*dt);
  function step(q,h) {
    const a=derivative(q), b=derivative(advance(q,a,h/2));
    const c=derivative(advance(q,b,h/2)), d=derivative(advance(q,c,h));
    return q.map((x,i)=>x+h*(a[i]+2*b[i]+2*c[i]+d[i])/6);
  }
  function project(q) {
    const [roll,aspect,shear,k] = p.projection;
    const r = p.lengths[0]+p.lengths[1];
    const xy=[p.pivot];
    let x=0,y=0;
    p.lengths.forEach((length,j)=>{
      x+=length*Math.sin(q[j]+roll);
      y+=length*Math.cos(q[j]+roll);
      const X=x+shear*y, Y=aspect*y-.45*r;
      const f=1+k*(X*X+Y*Y)/(r*r);
      xy.push([p.pivot[0]+f*X, p.pivot[1]+f*Y+(.45+k*.45**3)*r]);
    });
    return xy;
  }
  let q=p.initial_state.slice();
  q[0]+=degrees*Math.PI/180;
  return times.map((t,i)=>{
    if(i) {
      const dt=t-times[i-1], n=Math.ceil(dt*480);
      for(let j=0;j<n;j++) q=step(q,dt/n);
    }
    return project(q);
  });
}
