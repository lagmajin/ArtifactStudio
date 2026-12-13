int2 center(){return int2(Size.x/2,Size.y/3);}
bool disk(int2 d){
    int r=int(Size.y*2/5);
    return d.x*d.x+d.y*d.y<=r*r;
}
bool hiddenTile(uint2 g){
    int2 p=int2(16*(g+Area.origin))-center();
    return !Reset && Stage!=30 && disk(max(abs(p-2),abs(p+17)));
}
