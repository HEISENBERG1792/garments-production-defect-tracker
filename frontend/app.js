// Sidebar toggle, dialogs, table search
const sb=document.querySelector('.sidebar');
document.querySelector('.menu-btn')?.addEventListener('click',()=>sb.classList.toggle('open'));
document.querySelector('.overlay')?.addEventListener('click',()=>sb.classList.remove('open'));
document.querySelectorAll('[data-open]').forEach(b=>b.addEventListener('click',()=>document.getElementById(b.dataset.open).showModal()));
document.querySelectorAll('[data-close]').forEach(b=>b.addEventListener('click',()=>b.closest('dialog').close()));
document.querySelectorAll('[data-filter]').forEach(i=>i.addEventListener('input',()=>{
  const q=i.value.toLowerCase();
  document.querySelectorAll(i.dataset.filter+' tbody tr').forEach(r=>r.hidden=!r.textContent.toLowerCase().includes(q));
}));
