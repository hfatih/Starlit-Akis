//!PARAM akVisible
//!TYPE DYNAMIC float
0

//!PARAM akW
//!TYPE DYNAMIC float
0

//!PARAM akH
//!TYPE DYNAMIC float
0

//!PARAM akLeft
//!TYPE DYNAMIC float
0

//!PARAM akTop
//!TYPE DYNAMIC float
0

//!PARAM akVW
//!TYPE DYNAMIC float
0

//!PARAM akVH
//!TYPE DYNAMIC float
0

//!PARAM akMenu
//!TYPE DYNAMIC float
0

//!PARAM akPanelW
//!TYPE DYNAMIC float
0

//!PARAM akPanelOnly
//!TYPE DYNAMIC float
0

//!PARAM akBlur
//!TYPE DYNAMIC float
0

//!HOOK OUTPUT
//!BIND HOOKED
//!DESC Akis - glass under the controls
//!WHEN akVisible

// Map the video rectangle onto the OSD, including black bars.
vec4 hook() {
    vec2 uv = HOOKED_pos;
    vec4 original = HOOKED_tex(uv);
    vec2 size = max(vec2(akVW,akVH),vec2(1.0));
    vec2 p = uv * size + vec2(akLeft,akTop);
    // The bottom strip follows the full window. The optional flyout floats above it.
    float d=akH-94.-p.y;
    vec2 v=vec2(0.,p.y-akH+47.);
    vec2 normal=vec2(0.,-1.);
    bool header=p.y<51.;
    if(header){d=p.y-51.;v=vec2(0.,p.y-25.);normal=vec2(0.,1.);}
    bool strip=d<=0.;
    if(strip && akPanelOnly>0.) return original;
    if(!strip) {
        if (akMenu < 1.) return original;
        vec2 halfSize=vec2(akPanelW*.5,akMenu*.5);
        v=p-vec2(akW-16.-halfSize.x,akH-106.-halfSize.y);
        vec2 q=abs(v)-halfSize+15.;
        d=length(max(q,0.))+min(max(q.x,q.y),0.)-15.;
        if(d>0.) return original;
        normal=sign(v)*max(q,0.)/max(length(max(q,0.)),.001);
    }
    float edge=smoothstep(-13.,0.,d);
    vec2 mid=uv-(normal*edge*(strip?1.3:6.)+v*.012)/size;
    vec2 r=vec2((strip ? akBlur*.84 : akBlur*1.75)*(1.-.63*edge))/size;
    vec3 blur=HOOKED_tex(mid).rgb*2.;
    for(int i=0;i<16;i++) {
        float k=float(i)+.5;
        vec2 off=vec2(cos(2.39996*k),sin(2.39996*k))*sqrt(k/16.);
        blur+=HOOKED_tex(mid+off*r).rgb;
    }
    blur/=18.;
    float y=dot(blur,vec3(.2126,.7152,.0722));
    vec3 c=mix(vec3(y),blur,1.16);
    if(!strip) c=c*(1.-.34*smoothstep(.4,1.,y))+.035;
    float shine=pow(abs(dot(normal,vec2(.57,.82))),3.)*edge;
    c+=vec3(.96,.99,1.)*(.16*shine+.078*smoothstep(-2.,0.,d));
    return vec4(mix(original.rgb,c,smoothstep(0.,header?15.:1.,-d)),original.a);
}
