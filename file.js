async function openFile() {
  const status = document.querySelector('[role=status]');
  try {
    const id = new URLSearchParams(location.search).get('id');
    const index = await (await fetch('file-index.json')).json();
    if (!Object.hasOwn(index, id)) throw new Error();
    const {name, parts} = index[id];
    document.querySelector('h1').textContent = name;
    const buffers = [];
    for (let i = 0; i < parts; i++) {
      const response = await fetch('files/' + id + '/' + i);
      if (!response.ok) throw new Error();
      buffers.push(await response.arrayBuffer());
      status.textContent = 'Preparing file · ' + Math.round(100 * buffers.length / parts) + '%';
    }
    const pdf = name.toLowerCase().endsWith('.pdf');
    const url = URL.createObjectURL(new Blob(buffers, {type: pdf ? 'application/pdf' : 'application/octet-stream'}));
    const link = document.querySelector('#download');
    link.href = url;
    link.download = name;
    link.hidden = false;
    status.textContent = 'Your file is ready.';
    if (pdf) location.replace(url);
    else link.click();
  } catch {
    status.textContent = 'The file could not be loaded. Refresh this page to try again.';
  }
}
openFile();
