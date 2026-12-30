const fs=require('fs'),vm=require('vm'),assert=require('assert')
for (const file of [require('path').join(__dirname,'studio.html')]){
 const doc=fs.readFileSync(file,'utf8'),code=doc.split('<script>')[1].split('</script>')[0],els={}
 const list=[]
 class Element{
  constructor(d={}){this.dataset=d;this.classList={toggle(){}};this.textContent='';this.value='4';this.hidden=false;this.style={};this.clientWidth=390;this.clientHeight=130;this.children=[]}
  getContext(){return {createLinearGradient(){return {addColorStop(){}}},scale(){},beginPath(){},lineTo(){},stroke(){}}}
  insertAdjacentHTML(){} append(...items){this.children.push(...items)}replaceChildren(...items){this.children=items}setAttribute(){}
 }
 for(let m of doc.matchAll(/<(button|details|input|select|section|span|div|p|canvas|pre|b|h[12])([^>]*)>/g)){
 const attrs=m[2],el=new Element();el.tag=m[1];list.push(el)
 const id=attrs.match(/\bid="([^"]+)"/)?.[1];if(id){els[id]=el;el.id=id}
 for (let a of attrs.matchAll(/data-(\w+)="([^"]+)"/g))el.dataset[a[1]]=a[2]
 }
 const qs=x=>list.filter(n=>x.split(',').some(y=>{let m=y.match(/data-(\w+)(?:="([^"]+)")?/);if(!m)return n.tag===y;return n.dataset[m[1]]&&(!m[2]||n.dataset[m[1]]===m[2])}))
 const box={document:{getElementById:id=>els[id],createElement:()=>new Element(),querySelectorAll:qs},Option:Element,ResizeObserver:class{observe(){}},setInterval:()=>{},webkit:{messageHandlers:{studio:{postMessage:m=>box.latest=m}}}}
 box.window=box;vm.createContext(box);vm.runInContext(code,box)
 assert.equal(box.latest.action,'state')
 box.receive({event:'state',games:[{title:'Sample',path:'/input',fp:'123',size:4,files:71,registered:true,exists:true}],free:12,history:[],checks:{},profiles:[]})
 box.receive({event:'done',code:0})
 assert.equal(els.appName.value,'Sample');els.showData.onclick();assert.equal(box.latest.action,'showData');assert.equal(box.latest.path,'/input')
 els.appName.value='My Game';els.appName.oninput()
 assert.equal(els.fileName.textContent,'My Game.ipa')
 els.iconPick.onclick();assert.equal(box.latest.action,'pickIcon')
 box.receive({event:'icon',url:'data:image/png;base64,AA'})
 assert(!els.make.disabled);els.make.onclick();assert.equal(box.latest.opt,'O2')
 assert.equal(box.latest.appName,'My Game');assert.equal(box.latest.customIcon,true)
 box.receive({event:'stage',value:'compile'});box.receive({event:'log',lines:['test']})
 box.receive({event:'result',folder:'mytest',ok:true});box.receive({event:'done',code:0})
 assert(!els.reveal.hidden);els.reveal.onclick();assert.equal(box.latest.sub,'mytest')
 qs('[data-opt]')[0].onclick();assert(els.reveal.hidden);els.make.onclick();assert.equal(box.latest.opt,'O1')
 box.receive({event:'cancel'});qs('[data-tab]')[1].onclick();assert(!els.history.hidden)
 qs('[data-action="compare"]')[0].onclick();box.receive({event:'reference',config:{directory:'ref',compiler_flags:{O1:12}}});box.receive({event:'done',code:0});assert(!els.reference.hidden)
 qs('[data-action="doctor"]')[0].onclick();assert.equal(box.latest.action,'doctor')
 box.receive({event:'done',code:0})
 const sample={event:'state',games:[{title:'Trial',path:'/trial',fp:'abc',size:2,files:3,registered:false,trial:true,exists:true}],free:40,history:[],checks:{},profiles:[]}
 box.receive({...sample,readiness:['Graphics unavailable']});assert(els.make.disabled);assert(els.hint.textContent.includes('Graphics unavailable'))
 box.receive(sample);assert(!els.make.disabled);assert(!els.diagnosticRow.hidden)
 els.diagnostic.value='probe';els.diagnostic.onchange();assert(!els.probeHint.hidden)
 els.repair.value='0x82100010';els.repair.oninput();els.make.onclick();assert.equal(box.latest.action,'trial');assert.equal(box.latest.diagnostic,'probe');assert.equal(box.latest.repair,'0x82100010');assert.equal(box.latest.repairFingerprint,'abc');assert(els.advSummary.textContent.includes('Repair on'))
 box.receive({event:'preparation',folder:'trial-abc'});qs('[data-action="logs"]')[0].onclick();assert.equal(box.latest.sub,'trial-abc')
 box.receive({event:'stage',value:'template'});assert.equal(els.steps.children.length,7)
 box.receive({event:'warning',message:'launch warning'});box.receive({event:'result',folder:'new',ok:true});box.receive({event:'done',code:0});assert.equal(els.outcome.textContent,'launch warning')
 sample.games[0].trial=false;sample.games[0].multi=true;box.receive(sample);assert(els.make.disabled)
 assert(els.entryHint.textContent.includes('Choose game'))
 sample.games[0].entries=[{path:'default.xex',size:123,sha256:'a'.repeat(64)},{path:'data/another file.xex',size:500,sha256:'b'.repeat(64)},{path:'bad.xex',size:3,sha256:null}]
 sample.free=12.6
 box.receive(sample);assert(!els.disk.hidden);assert(els.make.disabled);assert.equal(els.entryChoice.children.length,4)
 assert(els.entryChoice.children[3].disabled)
 els.entryChoice.value='default.xex';els.entryChoice.onchange()
 assert(!els.make.disabled);els.make.onclick()
 assert.equal(box.latest.action,'trial');assert.equal(box.latest.entry,'default.xex');assert.equal(box.latest.layout,'slots')
 assert.equal(box.latest.fingerprint,'a'.repeat(64))
 box.receive({event:'cancel'})
 els.entryChoice.value='data/another file.xex';els.entryChoice.onchange()
 els.touch.value='original';els.touch.onchange();els.make.onclick()
 assert.equal(box.latest.fingerprint,'b'.repeat(64));assert.equal(box.latest.layout,'original')
 box.receive({event:'cancel'})
 assert.equal(box.latest.target,'ios')
 assert(!els.target)
 els.jobs.value='6';els.jobs.onchange();assert(els.advSummary.textContent.includes('6 jobs'))
 qs('[data-action="inspect"]')[0].onclick()
 box.receive({event:'imported',path:'/trial',blockers:[]});box.receive(sample);box.receive({event:'done',code:0})
 assert(els.make.disabled);assert.equal(els.entryChoice.value,'');assert(els.outcome.textContent.includes("Choose the executable"))
}
console.log("UI bridge simulations passed")
