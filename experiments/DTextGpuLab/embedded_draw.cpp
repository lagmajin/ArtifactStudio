#include "embedded_draw.h"
#include <stdio.h>
#include <string.h>

static_assert(sizeof(DGCommand)==24 && sizeof(DGBlob)==16);
static unsigned char storage[9][65536];
static unsigned char image[960*540*4], firstFrame[sizeof(image)];

int main() {
    const char* files[]={"vb","ib","cb","atlas","atlas1","atlas2","atlas3","vs.bin","ps.bin"};
    DGBlob inputs[9]{};
    for(unsigned i=0;i<9;i++){
        FILE* f=fopen(files[i],"rb");
        if(!f)return 1;
        inputs[i]={storage[i],fread(storage[i],1,sizeof(storage[i]),f)};
        if(fgetc(f)!=EOF || ferror(f))return 2;
        fclose(f);
    }
    DGCommand commands[]={{0,6,1,0,0,0},{1,6,1,0,6,0},{0,6,4,12,0,0}};
    if(dg_open(inputs,8) || !dg_open(inputs,9) || dg_open(inputs,9))return 3;
    memset(storage,0,sizeof(storage));
    DGCommand bad{1,6,1,0,13,0};
    if(dg_draw(&bad,1,image,sizeof(image)) || dg_draw(commands,3,image,sizeof(image)-1))return 4;
    if(!dg_draw(commands,3,firstFrame,sizeof(firstFrame)))return 5;
    if(!dg_draw(commands,1,image,sizeof(image)) || !memcmp(image,firstFrame,sizeof(image)))return 6;
    FILE* single=fopen("single.raw","wb");
    if(!single || fwrite(image,1,sizeof(image),single)!=sizeof(image) || fclose(single))return 10;
    if(!dg_draw(commands,3,image,sizeof(image)) || memcmp(image,firstFrame,sizeof(image)))return 7;
    if(!dg_close() || dg_close() || dg_draw(commands,3,image,sizeof(image)))return 8;
    FILE* f=fopen("native.raw","wb");
    if(!f || fwrite(image,1,sizeof(image),f)!=sizeof(image))return 9;
    return fclose(f)!=0;
}
