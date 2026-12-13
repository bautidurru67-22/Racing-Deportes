class FemebalHistory extends HTMLElement {
  async connectedCallback() {
    const racing = this.hasAttribute('racing')
    this.replaceChildren()
    const add = (parent,tag,value) => {
      const el=document.createElement(tag)
      el.textContent=value
      parent.append(el)
      return el
    }
    const block=add(this,'section','')
    block.className='card'
    block.style.cssText='padding:16px;margin:14px auto;max-width:1050px;overflow:auto'
    add(block,'h2','Handball · FEMEBAL')
    const pending=add(block,'p','En proceso')
    if(racing){
      const select=add(block,'select','')
      select.setAttribute('aria-label','Equipo')
      for(const name of ['Masculino A · Segunda','Masculino B · Tercera','Femenino · Segunda'])add(select,'option',name)
      select.selectedIndex=this.getAttribute('racing')==='femenino'?2:0
      const panel=add(block,'div','')
      select.onchange=()=>{panel.hidden=select.selectedIndex!==0;pending.hidden=!panel.hidden&&panel.childElementCount>0}
      select.onchange()
    }
    const root=racing?block.lastElementChild:block
    try {
      const res=await fetch('https://xxezhcermghldofqpnsx.supabase.co/rest/v1/rpc/ida_femebal_history',{
        method:'POST',headers:{apikey:'sb_publishable_FevAedGHrxMGs4iVZ-j-0g_Yt0RFh_R','Content-Type':'application/json'},body:'{}',cache:'no-store'
      })
      if(!res.ok)return
      for(const t of await res.json()){
        add(root,'h3',t.competition+' · '+t.season)
        const link=add(root,'a','Histórico · FEMEBAL · Importado '+new Date(t.imported).toLocaleDateString('es-AR'))
        if(t.source.startsWith('https://www.femebal.com/'))link.href=t.source
        const group=title=>{const d=add(root,'details','');add(d,'summary',title);d.style.padding='10px 0';return d}
        const matches=group('Fixture · Resultados · Historial')
        for(const m of t.matches){
          if(racing&&![m.home,m.away].includes('Racing Club'))continue
          const row=add(matches,'details','')
          row.id='evento-'+m.id
          add(row,'summary',m.home+' '+m.home_score+' – '+m.away_score+' '+m.away)
          add(row,'p','Fecha '+m.round+' · '+new Date(m.date).toLocaleString('es-AR',{timeZone:'America/Argentina/Buenos_Aires'}))
          if(location.hash==='#'+row.id)matches.open=row.open=true
        }
        const table=add(group('Posiciones'),'table','')
        for(const values of [['#','Equipo','PJ','G','E','P','GF','GC','Dif','Pts'],...t.standings.map(x=>[x.position,x.team_original,x.pj,x.pg,x.pe,x.pp,x.gf,x.gc,x.df,x.pts])]){
          const row=add(table,'tr','')
          if(values[1]==='Racing Club')row.style.fontWeight='bold'
          for(const v of values)add(row,'td',v).style.padding='5px'
        }
        const scores=group('Goleadores')
        for(const a of t.scorers)if(!racing||a.club_original==='Racing Club')add(scores,'p',a.name_original+' · '+a.club_original+' · '+a.goals+' goles en '+a.games+' PJ')
        for(const title of ['Agenda','Playoffs','Plantel'])add(group(title),'p','En proceso')
        pending.hidden=!root.hidden
      }
    }catch{pending.hidden=false}
  }
}
if(!customElements.get('femebal-history'))customElements.define('femebal-history',FemebalHistory)
