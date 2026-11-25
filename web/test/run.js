'use strict';

const assert = require('assert').strict;
const net = require('net');

const axios = require('axios');

const { formatPrice, renderReceipt } = require('../src/receipt');
const { fetchSupplierPrices } = require('../src/suppliers');

// These tests must stay offline: any attempt to open a socket fails the run.
net.Socket.prototype.connect = function connect() {
  throw new Error('tests must not open network connections');
};

const tests = [];
function test(name, fn) {
  tests.push({ name, fn });
}

test('formatPrice formats euro cents', () => {
  assert.equal(formatPrice(1210), 'EUR 12.10');
  assert.equal(formatPrice(5), 'EUR 0.05');
});

test('renderReceipt prints one line per item and the total', () => {
  const text = renderReceipt({
    id: ' ch_test_123 ',
    items: [
      { name: '  Sourdough loaf ', quantity: 1, price: 650 },
      { name: 'Butter croissant', quantity: 2, price: 280 },
    ],
  });

  assert.equal(
    text,
    [
      'CRUMB BAKERY',
      'Order ch_test_123',
      '1 x Sourdough loaf             EUR 6.50',
      '2 x Butter croissant           EUR 5.60',
      'Total                         EUR 12.10',
      '',
    ].join('\n')
  );
});

test('fetchSupplierPrices reads the price list from the API', async () => {
  const seen = [];
  const originalAdapter = axios.defaults.adapter;
  // Swap the HTTP adapter so axios.get runs end to end without a request.
  axios.defaults.adapter = async (config) => {
    seen.push(config);
    return {
      data: JSON.stringify({
        prices: [
          { sku: 'FL-T65-25', name: 'Wheat flour T65, 25 kg', unit: 'bag', unit_price_cents: 1840 },
        ],
      }),
      status: 200,
      statusText: 'OK',
      headers: { 'content-type': 'application/json' },
      config,
      request: {},
    };
  };

  try {
    const prices = await fetchSupplierPrices('http://api.test');
    assert.deepEqual(prices, [
      { sku: 'FL-T65-25', name: 'Wheat flour T65, 25 kg', unit: 'bag', price: 'EUR 18.40' },
    ]);
    assert.equal(seen.length, 1);
    assert.equal(seen[0].method, 'get');
    assert.equal(seen[0].url, 'http://api.test/suppliers/prices');
    assert.equal(seen[0].timeout, 5000);
  } finally {
    axios.defaults.adapter = originalAdapter;
  }
});

async function run() {
  let failed = 0;
  for (const { name, fn } of tests) {
    try {
      await fn();
      console.log(`ok - ${name}`);
    } catch (err) {
      failed += 1;
      console.log(`not ok - ${name}`);
      console.log(err);
    }
  }
  console.log(`\n${tests.length - failed} passed, ${failed} failed`);
  process.exitCode = failed === 0 ? 0 : 1;
}

run();
