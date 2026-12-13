const form = document.querySelector('#form');
const input = document.querySelector('#input');
const button = document.querySelector('#button');
const messages = document.querySelector('#messages');
const suggestions = document.querySelector('#suggestions');

let previousQuestion = '';

const PDF_URL = 'https://wsava.org/wp-content/uploads/2024/07/WSAVA-VC-Guidelines-2024-Portuguese.pdf';

// transforma cada número de "(p. 13, 22)" em um link para aquela página do PDF
function addPageLinks(node, text) {
  text.split(/(\(p\.[\d,\s]+\))/).forEach((chunk, i) => {
    if (i % 2 === 0) return node.append(chunk);
    chunk.split(/(\d+)/).forEach((piece, j) => {
      if (j % 2 === 0) return node.append(piece);
      const link = document.createElement('a');
      link.href = `${PDF_URL}#page=${piece}`;
      link.target = '_blank';
      link.rel = 'noopener';
      link.textContent = piece;
      node.append(link);
    });
  });
}

function addMessage(text, type) {
  const message = document.createElement('div');
  message.className = `message ${type}`;
  // **texto** vira negrito, sem usar innerHTML
  text.split('**').forEach((part, i) => {
    const node = document.createElement(i % 2 ? 'strong' : 'span');
    // tira os asteriscos de *itálico*, como em *Giardia*
    addPageLinks(node, part.replace(/\*(?=\S)([^*\n]+)\*/g, '$1'));
    message.append(node);
  });
  messages.append(message);
  messages.scrollTop = messages.scrollHeight;
  return message;
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const text = input.value.trim();
  if (!text) return;

  suggestions.hidden = true;
  addMessage(text, 'user');
  input.value = '';
  button.disabled = true;
  // três pontinhos enquanto a resposta não chega
  const waiting = addMessage('', 'assistant typing');
  waiting.innerHTML = '<span></span><span></span><span></span>';
  waiting.setAttribute('aria-label', 'Consultando o guia');

  try {
    const response = await fetch('/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question: text, previous: previousQuestion }),
    });
    if (!response.ok) throw new Error();
    const { answer, question } = await response.json();
    addMessage(answer, 'assistant');
    previousQuestion = question; // já completada pelo servidor
  } catch {
    addMessage('Não consegui responder agora. Tente de novo em alguns minutos.', 'assistant error');
  }

  waiting.remove();
  button.disabled = false;
  input.focus();
});

suggestions.addEventListener('click', (event) => {
  const question = event.target.dataset.question;
  if (!question || button.disabled) return;
  input.value = question;
  form.requestSubmit();
});
