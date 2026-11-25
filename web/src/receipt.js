'use strict';

const _ = require('lodash');

// Plain-text receipt for the counter printer and confirmation emails.
const receiptTemplate = _.template(
  [
    'CRUMB BAKERY',
    'Order <%= orderId %>',
    '<% _.forEach(lines, function (line) { %><%= line.label %> <%= line.amount %>',
    '<% }); %>Total<%= total %>',
    '',
  ].join('\n')
);

function formatPrice(cents) {
  return `EUR ${(cents / 100).toFixed(2)}`;
}

function renderReceipt(order) {
  const lines = order.items.map((item) => ({
    label: _.padEnd(`${item.quantity} x ${_.trim(item.name)}`, 28),
    amount: _.padStart(formatPrice(item.quantity * item.price), 10),
  }));
  const total = _.sumBy(order.items, (item) => item.quantity * item.price);

  return receiptTemplate({
    orderId: _.trim(order.id),
    lines,
    total: _.padStart(formatPrice(total), 34),
  });
}

module.exports = { formatPrice, renderReceipt };
