const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const html = fs.readFileSync(path.join(__dirname, '../templates/index.html'), 'utf8');
const code = html.slice(html.indexOf('function setupHomeScreen'), html.indexOf('const fileInput '));

function setup(userAgent, standalone = false) {
  const events = {}, nodes = {};
  function getElementById(id) {
    return nodes[id] ??= {
      hidden: id === 'home-add', open: false,
      showModal() { this.open = true; },
      close() { this.open = false; },
      addEventListener(name, fn) { this[name] = fn; }
    };
  }
  vm.runInNewContext(code, {
    navigator: {userAgent}, document: {getElementById},
    location: {origin: 'http://192.168.1.10:8889'},
    window: {
      matchMedia: () => ({matches: standalone}),
      addEventListener(name, fn) { events[name] = fn; }
    }
  });
  return {events, nodes, button: getElementById('home-add'), guide: getElementById('home-guide')};
}

test('local HTTP guides show the correct phone instructions and saved address', async () => {
  for (const phone of ['iPhone', 'Android']) {
    const {button, guide, nodes} = setup(phone);
    assert.equal(button.hidden, false);
    await button.click();
    assert.equal(guide.open, true);
    assert.equal(nodes['home-ios'].hidden, phone !== 'iPhone');
    assert.equal(nodes['home-android'].hidden, phone !== 'Android');
    assert.equal(nodes['home-address'].textContent, 'http://192.168.1.10:8889');
  }
});

test('an available install prompt is used once and installation hides the button', async () => {
  const {events, button, guide} = setup('Android');
  let prompted = 0;
  events.beforeinstallprompt({
    preventDefault() {}, prompt() { prompted++; }, userChoice: Promise.resolve({outcome: 'dismissed'})
  });
  await button.click();
  assert.equal(guide.open, false);
  await button.click();
  assert.equal(prompted, 1);
  assert.equal(guide.open, true);
  events.appinstalled();
  assert.equal(guide.open, false);
  assert.equal(button.hidden, true);
});

test('no home screen button on desktop or in standalone mode', () => {
  assert.equal(setup('Windows').button.hidden, true);
  assert.equal(setup('Android', true).button.hidden, true);
});
