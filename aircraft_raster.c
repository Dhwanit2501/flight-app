/* Small orthographic, smooth-shaded Z-buffer renderer for the 1-bit panel.
 * Build: cc -O3 -shared -fPIC aircraft_raster.c -o assets/aircraft/raster.so -lm
 * No graphics server, runtime compiler, network or GPU required.
 */
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <float.h>

int aircraft_render(const float *tri, int count, float yaw, float pitch,
                    float zoom, float radius, float height, int w, int h,
                    uint8_t *output) {
    if (!tri || !output || count < 1 || count > 1000000 || w < 1 || h < 1 ||
        w > 2048 || h > 2048 || !isfinite(yaw) || !isfinite(pitch) ||
        !isfinite(zoom) || radius <= 0 || zoom <= 0) return -1;
    float *depth = malloc((size_t)w*h*sizeof(float));
    float *tone = calloc((size_t)w*h,sizeof(float));
    if (!depth || !tone) { free(depth); free(tone); return -2; }
    for(int i=0;i<w*h;i++) depth[i] = -FLT_MAX;
    float a=yaw*0.01745329252f, e=pitch*0.01745329252f;
    float ca=cosf(a), sa=sinf(a), ce=cosf(e), se=sinf(e);
    /* Gentle view-dependent paint sheen; no screen-wide flashing effect. */
    /* Fixed upper-left camera-space lamp. +Y up, +Z toward viewer. */
    const float lx=-.45f, ly=.55f, lz=.704f;
    float hx=lx, hy=ly, hz=lz+1;
    float hl=sqrtf(hx*hx+hy*hy+hz*hz);
    hx/=hl; hy/=hl; hz/=hl;
    float extent=fmaxf(radius*2, (radius*fabsf(se)+height*fabsf(ce))*2*w/h)*1.06f;
    float scale=w/extent*zoom;
    for(int t=0;t<count;t++) {
        const float *f=tri+t*19;
        float x[3],y[3],z[3],v[3];
        for(int k=0;k<3;k++) {
            const float *p=f+k*6;
            x[k]=w*.5f+(-ca*p[0]-sa*p[1])*scale;
            y[k]=h*.5f-(sa*se*p[0]-ca*se*p[1]+ce*p[2])*scale;
            z[k]=-sa*ce*p[0]+ca*ce*p[1]+se*p[2];
            float nx=-ca*p[3]-sa*p[4];
            float ny=sa*se*p[3]-ca*se*p[4]+ce*p[5];
            float nz=-sa*ce*p[3]+ca*ce*p[4]+se*p[5];
            float nl=sqrtf(nx*nx+ny*ny+nz*nz);
            if(nl>1e-8f) { nx/=nl; ny/=nl; nz/=nl; }
            /* Face-forward for two-sided thin wings; never absolute light dots. */
            if(nz<0) { nx=-nx; ny=-ny; nz=-nz; }
            float key=fmaxf(0,lx*nx+ly*ny+lz*nz);
            float fill=fmaxf(0,.60f*nx-.20f*ny+.775f*nz);
            float sheen=fminf(1,fmaxf(0,hx*nx+hy*ny+hz*nz));
            sheen*=sheen; sheen*=sheen; sheen*=sheen;
            v[k]=f[18]*310*(.26f+.59f*key+.15f*fill+.08f*sheen);
        }
        float area=(y[1]-y[2])*(x[0]-x[2])+(x[2]-x[1])*(y[0]-y[2]);
        if(fabsf(area)<1e-7f) continue;
        int x0=fmaxf(0,floorf(fminf(x[0],fminf(x[1],x[2]))));
        int x1=fminf(w-1,ceilf(fmaxf(x[0],fmaxf(x[1],x[2]))));
        int y0=fmaxf(0,floorf(fminf(y[0],fminf(y[1],y[2]))));
        int y1=fminf(h-1,ceilf(fmaxf(y[0],fmaxf(y[1],y[2]))));
        float inv=1/area;
        for(int py=y0;py<=y1;py++) for(int px=x0;px<=x1;px++) {
            float ax=px+.5f-x[2], ay=py+.5f-y[2];
            float b0=((y[1]-y[2])*ax+(x[2]-x[1])*ay)*inv;
            float b1=((y[2]-y[0])*ax+(x[0]-x[2])*ay)*inv;
            float b2=1-b0-b1;
            if(b0<-.00001f || b1<-.00001f || b2<-.00001f) continue;
            int i=py*w+px;
            float d=b0*z[0]+b1*z[1]+b2*z[2];
            if(d>=depth[i]) { depth[i]=d; tone[i]=b0*v[0]+b1*v[1]+b2*v[2]; }
        }
    }
    const int bayer[16]={0,8,2,10,12,4,14,6,3,11,1,9,15,7,13,5};
    for(int y=0;y<h;y++) for(int x=0;x<w;x++) {
        int i=y*w+x;
        int covered=depth[i]>-FLT_MAX;
        int edge=covered && ((x>0 && depth[i-1]==-FLT_MAX) ||
                   (x<w-1 && depth[i+1]==-FLT_MAX) ||
                   (y>0 && depth[i-w]==-FLT_MAX) || (y<h-1 && depth[i+w]==-FLT_MAX));
        /* Solid highlights and sparse lit midtones, with continuous ramps
         * rather than hard bands while rotating. Keep dark materials dark. */
        float t=tone[i], clean;
        if(t<=40) clean=0;
        else if(t<110) clean=(t-40)*(176.0f/70.0f);
        else if(t<200) clean=176+(t-110)*(79.0f/90.0f);
        else clean=255;
        output[i]=(covered && (edge || clean>bayer[(y%4)*4+x%4]*16+7))?255:0;
    }
    free(depth); free(tone);
    return 0;
}
