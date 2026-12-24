// © 2026 Каменский Ярослав Владиславович
document.querySelector('#image').addEventListener('change', event => {
  const name = document.querySelector('#name');
  if (!name.value.trim() && event.target.files[0]) {
    name.value = event.target.files[0].name.replace(/\.[^.]+$/, '').slice(0, 80);
  }
});
