// © Каменский Ярослав, 2026
const imageForm = document.querySelector('#image-form');
if (imageForm) {
  const output = document.querySelector('#image-result');
  const preview = document.querySelector('#preview');
  const button = imageForm.querySelector('button');
  let previewUrl;
  imageForm.addEventListener('submit', async event => {
    event.preventDefault();
    button.disabled = true;
    output.textContent = 'Проверяю файл…';
    try {
      const data = new FormData(imageForm);
      const response = await fetch('/size2json', { method: 'POST', body: data });
      const result = await response.json();
      if (!response.ok) throw new Error('Сервер не смог прочитать PNG. Проверьте формат и размер файла.');
      output.textContent = `${result.width} × ${result.height} пикселей`;
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      previewUrl = URL.createObjectURL(data.get('image'));
      preview.src = previewUrl;
      preview.hidden = false;
    } catch (error) {
      output.textContent = error.message;
      preview.hidden = true;
    } finally {
      button.disabled = false;
    }
  });
}

const conversionForm = document.querySelector('#conversion-form');
if (conversionForm) {
  const output = document.querySelector('#conversion-result');
  const direction = conversionForm.elements.direction;
  const button = conversionForm.querySelector('button');
  try {
    const response = await fetch('/api/conversions');
    if (!response.ok) throw new Error('Не удалось загрузить направления.');
    for (const item of (await response.json()).directions) {
      direction.add(new Option(item === 'C→F' ? 'Цельсий → Фаренгейт' : 'Фаренгейт → Цельсий', item));
    }
    direction.disabled = false;
    button.disabled = false;
  } catch (error) {
    output.textContent = error.message;
  }
  conversionForm.addEventListener('submit', async event => {
    event.preventDefault();
    button.disabled = true;
    try {
      const answer = await fetch('/api/conversions', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ direction: direction.value, value: conversionForm.elements.value.valueAsNumber }),
      });
      const data = await answer.json();
      if (!answer.ok) throw new Error(data.error);
      const [source, target] = data.direction.split('→');
      output.textContent = `${data.value} °${source} = ${data.result} °${target}`;
    } catch (error) {
      output.textContent = error.message;
    } finally {
      button.disabled = false;
    }
  });
}
