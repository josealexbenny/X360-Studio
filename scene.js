// Panorama behind the touch designer. The installed iOS app uses the live game.
function panorama(){
 let seed=425,r=()=>((seed=(Math.imul(seed,1664525)+1013904223)>>>0)/4294967296)
 let s='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1500 1000" preserveAspectRatio="xMidYMid slice"><defs>'
 const grad=(k,a)=>{s+='<linearGradient id="'+k+'" x1="0" x2="0" y1="0" y2="1">'+a.map(([o,c])=>'<stop offset="'+o+'" stop-color="'+c+'"/>').join('')+'</linearGradient>'}
 grad('sky',[[0,'#10243c'],[.21,'#385579'],[.37,'#987593'],[.475,'#ed9380'],[.59,'#ffc084'],[1,'#446587']])
 grad('lake',[[0,'#cc8090'],[.18,'#906889'],[.43,'#425575'],[.9,'#0b213c']])
 grad('mist',[[0,'#504569'],[1,'#bc7884']])
 grad('ridge',[[0,'#293458'],[1,'#745273']])
 grad('near',[[0,'#0c233b'],[1,'#263b54']])
 grad('road',[[0,'#615366'],[.4,'#29304a'],[1,'#0a182b']])
 s+='<radialGradient id="bloom"><stop stop-color="#fff0a6"/><stop offset=".38" stop-color="#ff9464" stop-opacity=".64"/><stop offset="1" stop-color="#ffac79" stop-opacity="0"/></radialGradient><radialGradient id="shade"><stop offset=".38" stop-color="#01091e" stop-opacity="0"/><stop offset="1" stop-color="#01091d" stop-opacity=".54"/></radialGradient></defs>'
 const path=(pts,c,opacity=1)=>s+='<path d="'+pts+'" fill="'+c+'" opacity="'+opacity+'"/>'
 const oval=(x,y,a,b,c,opacity=1)=>s+='<ellipse cx="'+x+'" cy="'+y+'" rx="'+a+'" ry="'+b+'" fill="'+c+'" opacity="'+opacity+'"/>'
 path('M0 0H1500V1000H0Z','url(#sky)')
 for(let i=0;i<138;i++)oval(r()*1500,r()*320,.3+r(),.9,'#ffffed',r()*.78)
 oval(837,453,430,403,'url(#bloom)')
 oval(837,453,78,78,'#ffebb2')
 for(let i=0;i<75;i++){const x=r()*1750-175,y=180+r()*342,w=r()*265+7;path('M'+x+' '+y+'l'+w*.52+' -'+r()*9+' '+w*.48+' 3 -'+w+' 2',y<345?'#ffb4af':'#ffe2ad',.04+r()*.22)}
 function line(points,depth,noise){
 let a=[]
 function half(x,y,X,Y,d,u){if(!d){a.push([x,y]);return}let m=(x+X)/2,h=(y+Y)/2+u*(r()-.5);half(x,y,m,h,d-1,u*.63);half(m,h,X,Y,d-1,u*.63)}
 for(let i=1;i<points.length;i++)half(...points[i-1],...points[i],depth,noise)
 a.push(points[points.length-1]);return a
 }
 const pine=(x,y,h,c)=>{
 let a='M'+x+' '+(y-h);for(let j=1;j<=7;j++)a+='L'+(x+h*(j*.021+r()*.04))+' '+(y-h+j*h*.14)+'l-'+h*j*.015+' -'+h*.03
 a+='L'+(x-h*.17)+' '+y
 for(let j=6;j>=1;j--)a+='L'+(x-h*j*.008)+' '+(y-h+j*h*.14)+'l-'+h*(.03+j*.014)+' '+h*.025
 path(a+'Z',c)
 }
 function ridge(pts,c,noise,tree){
 const a=line(pts,5,noise);path('M'+a.map(p=>p.join(' ')).join('L')+'V1050H0Z',c)
 if(tree)for(const [x,y]of a)pine(x,y+7,tree*(.26+r()),c)
 }
 ridge([[0,280],[230,365],[346,312],[450,406],[607,358],[731,467],[810,496],[974,400],[1050,432],[1297,260],[1500,320]],'url(#mist)',58)
 ridge([[0,337],[300,460],[439,417],[565,452],[616,476],[819,555],[990,473],[1204,437],[1360,338],[1500,261]],'url(#ridge)',40)
 path('M0 564H1500V1000H0Z','url(#lake)')
 for(let i=0;i<500;i++){let y=565+r()*275,x=840+(r()-.5)*(95+(y-565)*.75);oval(x,y,r()*50+1,r()*2,'#ffc183',.52*(1-(y-565)/285)*r())}
 for(let i=0;i<240;i++)oval(r()*1500,565+r()*280,r()*95,.8,'#ffdcc3',.26*r())
 function bank(pts,c,tree){
  const a=line(pts,5,28);path('M'+a.map(p=>p.join(' ')).join('L')+'H'+a[0][0]+'Z',c)
  for(const [x,y]of a)pine(x,y+3,tree*(.22+r()),c)
 }
 bank([[1500,254],[1320,321],[1110,474],[941,513],[841,570],[779,595]],'#2f3c5d',27)
 bank([[0,200],[260,384],[400,429],[518,506],[604,543],[748,613]],'#253654',34)
 // A watchtower on the promontory.
 for(let i=0;i<4;i++){
  const x=1010,y=519-i*30,w=53-i*7
  path('M'+(x-w*.63)+' '+y+'v-25h'+w*1.26+'v25Z','#212e49')
  for(let j=-2;j<=2;j++)oval(x+j*w*.21,y-13,1.8,5.8,'#ffa36a',.69)
  path('M'+(x-w)+' '+(y-28)+'q'+w*.4+' 6 '+w+' -20q'+w*.6+' 26 '+w+' 20l-10 8h-'+(2*w-20)+'Z','#18283f')
 }
 path('M1006 386L1010 339L1014 386Z','#18283f')
 for(let i=0;i<15;i++){let x=650+r()*210,y=303+r()*80;path('M'+x+' '+y+'q4 -2 8 3q2 -4 8 -4q-6 2 -8 7Z','#202d42',.85)}
 bank([[0,438],[310,550],[385,619],[577,674],[649,703]],'#192e49',66)
 bank([[1500,302],[1255,495],[1140,577],[1100,670],[927,730]],'#10283f',75)
 for(let i=0;i<70;i++){const x=895+r()*317,y=567+r()*18;oval(x,y,1+r()*2,1.2,'#ffb578',r());oval(x,y+32,1,12*r(),'#ffb578',.2)}
 ridge([[0,378],[124,482],[286,622],[474,717],[723,762],[951,773],[1061,718],[1290,597],[1500,478]],'url(#near)',36,29)
 for(let j=0;j<100;j++){let x=r()*430;pine(x,823-x*.32,r()*307+56,'#0c2336');pine(1500-x,860-x*.33,r()*280+78,'#0b2133')}
 path('M0 765L705 735L1500 799V1000H0Z','#0d2033')
 path('M700 718C540 742 1150 780 528 840L0 986V1000H1500V953C1355 770 639 761 700 718Z','url(#road)')
 path('M700 718C565 754 1232 792 338 943L274 1000H339C1250 772 585 750 700 718','#e2a688',.42)
 path('M703 718C606 761 1112 778 784 966L755 1000H810C1085 774 616 759 703 718','#ffe1bf',.34)
 for(let i=0;i<54;i++){let a=r()*r(),x=760-a*620,y=788+187*a;oval(x,y,16*r(),1.6,'#ffd9a7',.25)}
 path('M0 0H1500V1000H0Z','url(#shade)')
 return s+'</svg>'
}
if(!embedded)by('art').innerHTML=panorama()
