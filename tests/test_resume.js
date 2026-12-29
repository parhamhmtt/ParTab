const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const html = fs.readFileSync(path.join(__dirname, '../templates/index.html'), 'utf8');
const code = html.slice(html.indexOf('const uploadSessions'), html.indexOf("uploadBtn.addEventListener('click'"));

test('resume partial chunk and recover a lost completion response', async () => {
  const calls = [];
  let offset = 0, complete = false;
  const upload = vm.runInNewContext(code + '\nuploadFile', {
    crypto: require('node:crypto').webcrypto, AbortController,
    localTransferIds: new Set(), progressLabel: {},
    rememberLocalTransfer() {}, makeTransferId: () => 'test',
    setTimeout(fn, delay) { if (delay < 45000) fn(); }, clearTimeout() {},
    async fetch(url, {body, headers}) {
      const action = url.split('/').pop();
      calls.push(action);
      if (action === 'chunk') {
        assert.equal(headers['X-Upload-Offset'], String(offset));
        if (!offset) {
          offset = 3;
          throw new Error('disconnected');
        }
        assert.equal(await body.text(), 'def');
        offset = 6;
      }
      if (action === 'complete') {
        complete = true;
        throw new Error('lost response');
      }
      return {ok: true, json: async () => ({upload_id: 'id', offset, complete})};
    }
  });
  await upload(new Blob(['abcdef']), () => {});
  assert.deepEqual(calls, ['init', 'chunk', 'status', 'chunk', 'complete', 'status']);
});
