from verify_pulse import dest,log,run as metrics
import json
data={}
for api in ('dx','vk'):
    for mode in ('time','prior','auto'):
        for i in range(1,4):
            t=[[float(x) for x in line.split()[1:]] for line in log(dest/api,mode+str(i)).splitlines() if line.startswith('trace ')][:300]
            assert len(t)==300
            origin=min(x for row in t for x in row[1:5] if x)
            for r in t:
                r[1:5]=[round(x-origin,5) if x else -1 for x in r[1:5]]
            data[api+mode+str(i)]=[t,metrics(api,mode,i)]
html="""<!doctype html><html lang="ja"><meta charset="utf-8"><title>8K HDR | GPU timeline</title>
<style>body{background:#101720;color:#e8f0fb;font:15px system-ui;max-width:1150px;padding:4vw;margin:auto}
small,p{color:#b3c1d3;line-height:1.8}select,input{margin:0 12px 0 4px;accent-color:#44dace;vertical-align:middle}
select{padding:9px;background:#1c2836;color:white;border:1px solid #47607a}b{font-size:24px;color:#fff}
section{display:flex;flex-wrap:wrap;gap:3em;margin:25px 0}canvas{width:100%;background:#162231}input{width:43%}
h1{font-weight:500;letter-spacing:.02em}</style>
<small>8K HDR　／　500 layers　／　300 frames　／　RTX 4070 Ti</small>
<h1>固定条件と自動制御のGPUタイムライン</h1>
<select id="api"><option value="dx">DirectX 12</option><option value="vk">Vulkan</option></select>
<select id="mode"><option value="time">今回のD版・固定</option><option value="auto">今回のD版・自動</option><option value="prior">前回のD版・固定</option></select>
<select id="trial"><option>1</option><option selected>2</option><option>3</option></select>
<section id="stats"></section>
<canvas id="plot" width="1800" height="355"></canvas>
<p>中心フレーム <input id="pos" type="range" min="0" max="299" value="50"><span id="num"></span>　
<select id="span"><option>8</option><option selected>24</option><option>100</option><option>300</option></select>枚</p>
<p id="detail"></p><small>順再生 0〜99　／　逆再生 100〜199　／　スクラブ 200〜299<br>
横軸は最初のGPU処理からの経過時間。各色の数字は再生順。重複はタイムスタンプ区間の交差。CPU待ちは出力枠の再利用と転送完了に伴うフェンス待ちの合計。上の数値は選んだ試行の全300枚を集計。固定は1枚ごとに完了待ち。自動は画質と同期条件が異なる。</small>
<script>const db=DATA;
const el=id=>document.getElementById(id),ctx=el("plot").getContext("2d");
function show(){
 const [t,m]=db[el("api").value+el("mode").value+el("trial").value];
 const k=+el("pos").value,n=+el("span").value,start=Math.max(0,Math.min(300-n,k-Math.floor(n/2)));
 el("num").textContent=k;
 el("stats").innerHTML=[["経過",m.wall],["転送",m.upload],["重複",m.overlap],["重複率",m.ratio],["CPU待ち",m.host]].map(([a,b])=>'<div>'+a+'<br><b>'+b.toFixed(1)+'</b> '+(a==="重複率"?"%":"ms")+'</div>').join("");
 const frames=t.slice(start,start+n),a=Math.min(...frames.flatMap(r=>[r[1],r[3]]).filter(x=>x>=0)),b=Math.max(...frames.flatMap(r=>[r[2],r[4]]));
 const X=x=>152+1610*(x-a)/(b-a);
 ctx.clearRect(0,0,1800,355);ctx.font='22px sans-serif';
 for(let i=0;i<=8;i++){let x=152+1610*i/8;ctx.fillStyle="#354456";ctx.fillRect(x,46,1,273);ctx.fillStyle="#cfdae8";ctx.fillText((a+i*(b-a)/8).toFixed(1),x-29,34)}
 function bar(lo,hi,y,color,txt=""){if(lo<0||hi<=lo)return;let l=X(lo),w=X(hi)-l;ctx.fillStyle=color;ctx.fillRect(l,y,Math.max(.8,w-1),64);if(w>56){ctx.fillStyle="#102030";ctx.fillText(txt,l+6,y+40)}}
 for(let [txt,y,color] of [["描画",66,"#5cdccb"],["転送",154,"#f4bd65"],["重複",242,"#ad9aff"]]){
 ctx.fillStyle=color;ctx.fillText(txt,35,y+40);
 for(let r of t){let j=y===66?1:3;if(r[j]===-1||r[j+1]<a||r[j]>b)continue;
 if(y!==242)bar(Math.max(a,r[j]),Math.min(b,r[j+1]),y,r[0]===k?"#ffffff":color,r[0]);
 else for(let g of t)bar(Math.max(a,r[3],g[1]),Math.min(b,r[4],g[2]),y,color)}
 }
 let r=t[k];el("detail").textContent="Frame "+k+"　描画 "+(r[2]-r[1]).toFixed(3)+" ms　転送 "+(r[4]-r[3]).toFixed(3)+" ms　CPU待ち "+(r[5]+r[6]).toFixed(3)+" ms";
}
document.querySelectorAll("input,select").forEach(e=>e.oninput=show);show();</script></html>"""
(dest/'timeline.html').write_text(html.replace('DATA',json.dumps(data,separators=(',',':'))),encoding='utf8')
