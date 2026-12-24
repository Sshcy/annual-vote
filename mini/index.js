const {env,service}=require('./config')
function call(path,data,cb,error=()=>{}){
 if(!env||!wx.cloud){error();return wx.showModal({title:'尚未连接云环境',content:'请先配置微信云托管环境 ID，并使用支持云开发的微信版本。',showCancel:false})}
 wx.cloud.callContainer({config:{env},path:'/api'+path,method:data?'POST':'GET',
 header:{'X-WX-SERVICE':service,'content-type':'application/json'},data:data||{}})
 .then(r=>{
 const body=r.data
 if(r.statusCode!==200||!body||typeof body!=='object'||body.error){
 error();return wx.showModal({title:'提示',content:body&&body.error||'服务异常，请稍后重试',showCancel:false})
 }
 cb(body)
 }).catch(()=>{error();wx.showToast({title:'连接失败，请重试',icon:'none'})})
}
Page({
 data:{loading:false,failed:false,stage:0,teams:[],people:[],names:[],num:'',team:null,person:null,target:null},
 onLoad(){this.back()},
 back(){
 this.setData({stage:0,loading:true,failed:false,teams:[],people:[],team:null,person:null,names:[],num:'',target:null,auth:null})
 call('',null,s=>this.setData({...s,loading:false}),()=>this.setData({loading:false,failed:true}))
 },
 group(e){
 const team=this.data.teams[e.detail.value]
 this.setData({team,person:null,names:this.data.people.filter(p=>p.team===team.id)})
 },
 member(e){this.setData({person:this.data.names[e.detail.value]})},
 number(e){this.setData({num:e.detail.value})},
 check(){
 const {person,team,num}=this.data
 if(!person||!(/^[0-9]{1,20}$/).test(num))return wx.showToast({title:'请填全身份信息',icon:'none'})
 const auth={person:person.id,team:team.id,num}
 call('/check',auth,s=>this.setData({auth:{...auth,rev:s.rev},teams:s.teams,stage:1,target:null}))
 },
 pick(e){this.setData({target:this.data.teams[e.currentTarget.dataset.i]})},
 vote(){
 const {auth,target}=this.data
 if(!target||this.data.sending)return
 wx.showModal({title:'确认投给'+target.name+'？',content:this.data.person.name+' · 参会号 '+auth.num+'，提交后无法自行修改',success:r=>{
 if(!r.confirm||this.data.sending)return
 this.setData({sending:true})
 call('/vote',{...auth,target:target.id},()=>this.setData({stage:2,num:'',auth:null,sending:false}),()=>this.setData({sending:false}))
 }})
 }
})
