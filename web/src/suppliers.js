'use strict';

const axios = require('axios');

const { formatPrice } = require('./receipt');

// Ingredient prices as synced by the Crumb API from the supplier.
async function fetchSupplierPrices(apiUrl) {
  const response = await axios.get(`${apiUrl}/suppliers/prices`, {
    headers: { Accept: 'application/json' },
    timeout: 5000,
  });

  return response.data.prices.map((row) => ({
    sku: row.sku,
    name: row.name,
    unit: row.unit,
    price: formatPrice(row.unit_price_cents),
  }));
}

module.exports = { fetchSupplierPrices };
