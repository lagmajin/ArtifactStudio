float4 vsMain(uint id : SV_VertexID) : SV_Position {
 return float4(id==1?3:-1,id==2?3:-1,0,1);
}
float4 psMain(float4 pos : SV_Position) : SV_Target {
 uint k=uint(pos.x)+17*uint(pos.y)+FRAME*29;
 return float4(float(k%1024)/256.0,float(int(k%257)-128)/256.0,float(k%31)/8.0,1);
}
