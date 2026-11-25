'use strict';

const http = require('http');

const { renderReceipt } = require('./receipt');
const { fetchSupplierPrices } = require('./suppliers');

const PORT = Number(process.env.PORT) || 3000;
const API_URL = process.env.API_URL || 'http://localhost:8080';

function readJson(req) {
  return new Promise((resolve, reject) => {
    let body = '';
    req.setEncoding('utf8');
    req.on('data', (chunk) => {
      body += chunk;
    });
    req.on('end', () => {
      try {
        resolve(JSON.parse(body));
      } catch (err) {
        reject(err);
      }
    });
    req.on('error', reject);
  });
}

function send(res, status, contentType, body) {
  res.writeHead(status, { 'Content-Type': contentType });
  res.end(body);
}

async function handle(req, res) {
  if (req.method === 'POST' && req.url === '/receipts') {
    let order;
    try {
      order = await readJson(req);
    } catch (err) {
      send(res, 400, 'text/plain; charset=utf-8', 'Invalid JSON\n');
      return;
    }
    send(res, 200, 'text/plain; charset=utf-8', renderReceipt(order));
  } else if (req.method === 'GET' && req.url === '/suppliers') {
    const prices = await fetchSupplierPrices(API_URL);
    send(res, 200, 'application/json', JSON.stringify({ prices }));
  } else {
    send(res, 404, 'text/plain; charset=utf-8', 'Not found\n');
  }
}

const server = http.createServer((req, res) => {
  handle(req, res).catch((err) => {
    console.error(err);
    send(res, 500, 'text/plain; charset=utf-8', 'Internal error\n');
  });
});

if (require.main === module) {
  server.listen(PORT, () => {
    console.log(`crumb-web listening on port ${PORT}`);
  });
}

module.exports = { handle, server };
