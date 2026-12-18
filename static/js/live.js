(function(){
  var handlers={}, tries=0, ws;
  window.MM={on:function(k,f){(handlers[k]=handlers[k]||[]).push(f)}};

  function setBadge(name,n){document.querySelectorAll('[data-badge="'+name+'"]').forEach(function(b){b.textContent=n; b.hidden=!n})}
  function toast(title,msg,link){
    var box=document.getElementById('live-toasts'); if(!box)return;
    var a=document.createElement('a'); a.className='live-toast'; a.href=link||'/notifications/';
    var b=document.createElement('b'); b.textContent=title; a.appendChild(b);
    if(msg){var s=document.createElement('span'); s.textContent=msg; a.appendChild(s)}
    box.appendChild(a); setTimeout(function(){a.remove()},6500);
  }
  MM.on('notification',function(d){ setBadge('bell',d.unread); toast(d.title,d.message,d.link) });
  MM.on('message',function(d){
    setBadge('chat',d.unread);
    if(window.MM_CHAT===d.match_id) return;               // already looking at this chat
    toast('New message from '+d.from,d.text,'/chat/'+d.match_id+'/');
  });

  function connect(){
    var proto=location.protocol==='https:'?'wss://':'ws://';
    ws=new WebSocket(proto+location.host+'/ws/notify/');
    ws.onopen=function(){tries=0};
    ws.onmessage=function(e){var d; try{d=JSON.parse(e.data)}catch(x){return}
      (handlers[d.kind]||[]).forEach(function(f){f(d)})};
    ws.onclose=function(){setTimeout(connect,Math.min(1000*Math.pow(2,tries++),15000))};
  }
  connect();
})();
