const { chromium } = require('playwright');
const fs = require('fs/promises');

// Change this one variable for each source listing page.
const SOURCE_URL = process.env.SOURCE_URL || 'https://example.com/car-listing-page';

// Local LuxAuto backend import endpoint.
const LOCAL_IMPORT_ENDPOINT = process.env.LOCAL_IMPORT_ENDPOINT || 'http://127.0.0.1:5000/admin/import-car';
const IMPORT_API_TOKEN = process.env.IMPORT_API_TOKEN || 'local-import-token';
const MAX_IMAGES = Number.parseInt(process.env.MAX_IMAGES || '40', 10);
const THUMBNAIL_INDEX = process.env.THUMBNAIL_INDEX ? Number.parseInt(process.env.THUMBNAIL_INDEX, 10) : null;
const IMAGE_URL_MUST_INCLUDE = clean(process.env.IMAGE_URL_MUST_INCLUDE || '').toLowerCase();
const IMAGE_URL_EXCLUDE = clean(process.env.IMAGE_URL_EXCLUDE || '').toLowerCase();
const DRY_RUN = /^(true|1|yes)$/i.test(process.env.DRY_RUN || '');

// If a source website has a different layout, change these selectors first.
// Keep them broad at first, then make them more specific for better accuracy.
const SELECTORS = {
  title: ['h1', '[data-testid*="title"]', '.vehicle-title', '.listing-title', '.title'],
  price: ['[data-testid*="price"]', '.price', '.vehicle-price', '.listing-price'],
  mileage: ['[data-testid*="mileage"]', '.mileage', '.odometer'],
  transmission: ['[data-testid*="transmission"]', '.transmission'],
  driveType: ['[data-testid*="drive"]', '.drive-type', '.drivetrain'],
  exteriorColor: ['[data-testid*="exterior"][data-testid*="color"]', '[data-testid*="exterior"][data-testid*="colour"]', '.exterior-color', '.exterior-colour'],
  interiorColor: ['[data-testid*="interior"][data-testid*="color"]', '[data-testid*="interior"][data-testid*="colour"]', '.interior-color', '.interior-colour'],
  description: ['[data-testid*="description"]', '.description', '.vehicle-description', '.listing-description'],
  images: [
    'main img',
    'article img',
    '[class*="gallery" i] img',
    '[class*="carousel" i] img',
    '[class*="slider" i] img',
    '[class*="swiper" i] img',
    '[class*="vehicle" i] img',
    '[class*="listing" i] img',
    'img'
  ]
};

const SPEC_ALIASES = {
  bodyStyle: ['Body Style', 'Body Type', 'Vehicle Type', 'Type', 'Car Type'],
  fuelType: ['Fuel Type', 'Fuel', 'Energy', 'Powertrain Fuel'],
  exteriorColor: ['Exterior Color', 'Exterior Colour', 'Exterior Paint', 'Paint Color', 'Paint Colour', 'Exterior'],
  factoryExteriorColor: ['Factory Exterior Color', 'Factory Exterior Colour', 'Factory Paint', 'Paint Name', 'Color Name', 'Colour Name', 'Exterior Paint Name'],
  carbonFiberExposure: ['Carbon Fiber', 'Carbon Fibre', 'Exposed Carbon', 'Carbon Body', 'Carbon Fiber Body', 'Carbon Fibre Body'],
  interiorColor: ['Interior Color', 'Interior Colour', 'Interior Trim Color', 'Interior Trim Colour', 'Interior'],
  interiorColor2: ['Secondary Interior Color', 'Secondary Interior Colour', 'Interior Color 2', 'Interior Colour 2', 'Contrast Color', 'Contrast Colour'],
  interiorMaterial: ['Interior Material', 'Upholstery', 'Seat Material', 'Trim Material', 'Interior Trim', 'Cabin Material'],
  seatType: ['Seats', 'Seat Type', 'Seat Style', 'Seat Specification', 'Front Seats'],
  stitchingColor: ['Stitching Color', 'Stitching Colour', 'Contrast Stitching', 'Stitching'],
  seatBeltColor: ['Seat Belt Color', 'Seat Belt Colour', 'Belts', 'Seat Belts'],
  engineType: ['Engine', 'Engine Type', 'Motor', 'Powertrain', 'Engine Specification'],
  engineLayout: ['Engine Layout', 'Engine Configuration', 'Configuration', 'Layout'],
  engineDisplacement: ['Displacement', 'Engine Size', 'Capacity', 'Cubic Capacity'],
  cylinders: ['Cylinders', 'Cylinder', 'Cylinder Count', 'No. of Cylinders', 'Number of Cylinders'],
  horsepower: ['Horsepower', 'Power', 'Max Power', 'Maximum Power', 'Output', 'Power Output', 'BHP', 'HP', 'PS'],
  torque: ['Torque', 'Max Torque', 'Maximum Torque', 'Torque Output'],
  topSpeed: ['Top Speed', 'Maximum Speed', 'Max Speed'],
  acceleration0100: ['0-100 km/h', '0 - 100 km/h', '0 to 100 km/h', '0-62 mph', '0 - 62 mph', '0-60 mph', '0 - 60 mph', 'Acceleration'],
  productionUnits: ['Production', 'Units Made', 'Units Built', 'Total Production', 'Production Units', 'Production Numbers', 'Number Built', 'Built', 'Limited To', 'Examples Built'],
  transmission: ['Transmission', 'Gearbox'],
  driveType: ['Drive Type', 'Drivetrain', 'Drive', 'Driven Wheels'],
  mileage: ['Mileage', 'Odometer', 'Kilometrage'],
  price: ['Price', 'Asking Price', 'Sale Price', 'Listing Price', 'Vehicle Price'],
  msrp: ['MSRP', 'Original MSRP', 'List Price', 'Base Price', 'Original Price']
};

const KNOWN_BRANDS = [
  'Acura', 'Alfa Romeo', 'Aston Martin', 'Audi', 'Bentley', 'BMW', 'Bugatti',
  'Cadillac', 'Ferrari', 'Genesis', 'Infiniti', 'Jaguar', 'Koenigsegg',
  'Lamborghini', 'Land Rover', 'Lexus', 'Lotus', 'Maserati', 'Maybach',
  'McLaren', 'Mercedes-Benz', 'Mercedes', 'Pagani', 'Porsche', 'Range Rover',
  'Rimac', 'Rolls-Royce', 'Rolls Royce', 'Tesla', 'Toyota', 'Volvo'
];

function clean(text) {
  return String(text || '').replace(/\s+/g, ' ').trim();
}

function unknownIfEmpty(value) {
  return clean(value) || 'Unknown';
}

function escapeRegex(value) {
  return String(value).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function flexibleTextPattern(value) {
  return escapeRegex(value).replace(/\s+/g, '\\s+').replace(/-/g, '[- ]');
}

function extractYear(text) {
  const match = clean(text).match(/\b(19|20)\d{2}\b/);
  return match ? match[0] : '';
}

function extractMoney(text, allowBareNumber = false) {
  const normalized = clean(text);
  if (!normalized || /\b(price on request|poa|call for price|contact for price|ask for price|on request)\b/i.test(normalized)) {
    return '';
  }

  const currencyMatch = normalized.match(/(?:USD|US\$|\$|EUR|€|GBP|£|AED|د\.إ)\s*[\d][\d,.\s]{3,}|\b[\d][\d,.\s]{3,}\s*(?:USD|EUR|GBP|AED)\b/i);
  if (currencyMatch) return currencyMatch[0];

  if (allowBareNumber) {
    const bareMatch = normalized.match(/\b[\d][\d,.\s]{4,}\b/);
    if (!bareMatch) return '';

    const numericValue = Number.parseInt(bareMatch[0].replace(/[^\d]/g, ''), 10);
    if (Number.isFinite(numericValue) && numericValue >= 5000) {
      return String(numericValue);
    }
  }

  return '';
}

function extractPrice(bodyText) {
  const labelledPrice = valueAfterLabel(bodyText, [
    'Price',
    'Asking Price',
    'Sale Price',
    'Listing Price',
    'Vehicle Price'
  ]);

  return extractMoney(labelledPrice, true) || extractMoney(bodyText, false);
}

function extractMileage(text) {
  const normalized = clean(text);
  const matches = [...normalized.matchAll(/[\d,.]+\s*(?:mi|miles|km|kilometers)\b/gi)];
  for (const match of matches) {
    const before = normalized.slice(Math.max(0, match.index - 6), match.index);
    const after = normalized.slice(match.index + match[0].length, match.index + match[0].length + 2);
    if (/[-]\s*$/.test(before) || after.startsWith('/')) continue;
    return match[0];
  }
  return '';
}

function extractMileageUnit(text) {
  return /\bkm|kilometers\b/i.test(text) ? 'km' : 'mi';
}

function extractFirstMatch(text, options) {
  const normalized = clean(text);
  return options.find((option) => new RegExp(`\\b${option}\\b`, 'i').test(normalized)) || '';
}

function extractNumberText(text) {
  const match = clean(text).match(/[\d,.]+/);
  return match ? match[0] : '';
}

function extractTorqueUnit(text) {
  return /\b(nm|n m|newton)/i.test(clean(text)) ? 'Nm' : 'lb-ft';
}

function normalizeSpecKey(label) {
  return clean(label)
    .toLowerCase()
    .replace(/colour/g, 'color')
    .replace(/fibre/g, 'fiber')
    .replace(/\([^)]*\)/g, ' ')
    .replace(/&/g, ' and ')
    .replace(/[^a-z0-9]+/g, ' ')
    .trim();
}

function isLabelLike(value) {
  const text = clean(value).toLowerCase();
  if (!text) return true;
  if (text.length > 90) return true;
  return [
    'brand', 'make', 'model', 'year', 'type', 'body', 'body style',
    'mileage', 'odometer', 'transmission', 'drive', 'drive type', 'drivetrain',
    'fuel', 'fuel type', 'exterior', 'interior', 'color', 'colour',
    'paint', 'specification', 'specifications', 'details', 'overview',
    'description', 'price', 'stock', 'vin'
  ].includes(text);
}

function usableFieldValue(value) {
  const text = clean(value);
  if (isLabelLike(text)) return '';
  if (/^(unknown|n\/a|na|null|none|-|--|_|\.)$/i.test(text)) return '';
  return text;
}

function sanitizeColor(value) {
  const text = usableFieldValue(value);
  if (!text) return '';
  if (/^(colour|color|exterior colour|exterior color|interior colour|interior color)$/i.test(text)) return '';
  return text;
}

function addSpecPair(pairs, label, value, source = 'page') {
  const cleanLabel = clean(label).replace(/:$/, '');
  const cleanValue = usableFieldValue(value);
  if (!cleanLabel || !cleanValue) return;
  if (cleanLabel.length > 80 || cleanValue.length > 220) return;
  if (normalizeSpecKey(cleanLabel) === normalizeSpecKey(cleanValue)) return;
  pairs.push({ label: cleanLabel, key: normalizeSpecKey(cleanLabel), value: cleanValue, source });
}

function findSpec(pairs, aliases) {
  const normalizedAliases = aliases.map(normalizeSpecKey).filter(Boolean);

  for (const alias of normalizedAliases) {
    const exact = pairs.find((pair) => pair.key === alias);
    if (exact) return exact.value;
  }

  for (const alias of normalizedAliases) {
    const contains = pairs.find((pair) => {
      if (!pair.key || !alias) return false;
      if (pair.key === 'color' || pair.key === 'colour') return false;
      return pair.key.includes(alias);
    });
    if (contains) return contains.value;
  }

  return '';
}

function splitColorParts(value) {
  const text = sanitizeColor(value);
  if (!text) return { first: '', second: '' };
  const parts = text
    .split(/\s*(?:\/|\+| and | with |,|;)\s*/i)
    .map(sanitizeColor)
    .filter(Boolean);
  return {
    first: parts[0] || text,
    second: parts[1] || ''
  };
}

function inferEngineLayout(value) {
  const text = clean(value);
  const match = text.match(/\b(V|W|Flat|Boxer|Inline|Straight|I)\s*-?\s*(\d{1,2})\b/i);
  if (!match) return '';
  const prefix = match[1].toLowerCase();
  const count = match[2];
  if (prefix === 'inline' || prefix === 'straight' || prefix === 'i') return `I${count}`;
  return `${match[1].toUpperCase()}${count}`;
}

function inferDisplacement(value) {
  const text = clean(value);
  const literMatch = text.match(/\b\d(?:\.\d)?\s*(?:l|litre|liter|litres|liters)\b/i);
  if (literMatch) return literMatch[0].replace(/\s+/g, ' ');
  const ccMatch = text.match(/\b\d{3,5}\s*cc\b/i);
  return ccMatch ? ccMatch[0].replace(/\s+/g, ' ') : '';
}

function parseTitle(title, bodyText) {
  const combined = `${title} ${bodyText}`;
  const year = extractYear(combined);
  const titleWithoutYear = clean(title.replace(year, ''));
  const brand = KNOWN_BRANDS.find((item) => new RegExp(`\\b${flexibleTextPattern(item)}\\b`, 'i').test(titleWithoutYear)) || '';
  let model = titleWithoutYear;

  if (brand) {
    model = clean(titleWithoutYear.replace(new RegExp(flexibleTextPattern(brand), 'i'), ''));
  }

  return {
    brand: unknownIfEmpty(brand),
    model: unknownIfEmpty(model),
    year: year || new Date().getFullYear().toString()
  };
}

function valueAfterLabel(bodyText, labels) {
  const lines = bodyText.split(/\n+/).map(clean).filter(Boolean);
  const orderedLabels = [...labels].sort((a, b) => b.length - a.length);

  for (const label of orderedLabels) {
    const escapedLabel = flexibleTextPattern(label);
    const labelRegex = new RegExp(`^${escapedLabel}\\s*:?\\s*(.+)$`, 'i');
    const sameLine = lines.find((line) => labelRegex.test(line));
    if (sameLine) {
      const value = usableFieldValue(sameLine.replace(labelRegex, '$1'));
      if (value) return value;
    }

    const exactLabelRegex = new RegExp(`^${escapedLabel}\\s*:?$`, 'i');
    const labelIndex = lines.findIndex((line) => exactLabelRegex.test(line));
    if (labelIndex >= 0) {
      for (let offset = 1; offset <= 5; offset += 1) {
        const candidate = usableFieldValue(lines[labelIndex + offset]);
        if (candidate) return candidate;
      }
    }
  }

  return '';
}

async function textFromSelectors(page, selectors) {
  for (const selector of selectors) {
    try {
      const locator = page.locator(selector).first();
      if (await locator.count()) {
        const text = usableFieldValue(await locator.innerText({ timeout: 1200 }));
        if (text) return text;
      }
    } catch (_) {
      // Try the next selector.
    }
  }
  return '';
}

async function autoScroll(page) {
  await page.evaluate(async () => {
    await new Promise((resolve) => {
      let totalHeight = 0;
      const distance = 600;
      const timer = setInterval(() => {
        window.scrollBy(0, distance);
        totalHeight += distance;
        if (totalHeight >= document.body.scrollHeight) {
          clearInterval(timer);
          resolve();
        }
      }, 150);
    });
  });
}

async function extractJsonLd(page) {
  return page.$$eval('script[type="application/ld+json"]', (scripts) => {
    const entries = [];
    const flatten = (item) => {
      if (!item) return;
      if (Array.isArray(item)) {
        item.forEach(flatten);
        return;
      }
      if (typeof item !== 'object') return;
      entries.push(item);
      if (item['@graph']) flatten(item['@graph']);
    };

    for (const script of scripts) {
      try {
        flatten(JSON.parse(script.textContent || ''));
      } catch (_) {
        // Ignore invalid structured data.
      }
    }
    return entries;
  }).catch(() => []);
}

async function collectSpecPairs(page) {
  return page.evaluate(() => {
    const cleanInside = (value) => String(value || '').replace(/\s+/g, ' ').trim();
    const pairs = [];
    const add = (label, value, source) => {
      const cleanLabel = cleanInside(label).replace(/:$/, '');
      const cleanValue = cleanInside(value);
      if (!cleanLabel || !cleanValue) return;
      if (cleanLabel.length > 80 || cleanValue.length > 220) return;
      pairs.push({ label: cleanLabel, value: cleanValue, source });
    };

    document.querySelectorAll('tr').forEach((row) => {
      const cells = Array.from(row.querySelectorAll('th,td')).map((cell) => cleanInside(cell.innerText));
      if (cells.length >= 2) add(cells[0], cells.slice(1).join(' '), 'table');
    });

    document.querySelectorAll('dt').forEach((dt) => {
      let dd = dt.nextElementSibling;
      while (dd && dd.tagName && dd.tagName.toLowerCase() !== 'dd') {
        dd = dd.nextElementSibling;
      }
      if (dd) add(dt.innerText, dd.innerText, 'definition-list');
    });

    document.querySelectorAll('[class*="spec" i], [class*="detail" i], [class*="feature" i], [class*="attribute" i], [class*="data" i]').forEach((container) => {
      const children = Array.from(container.children).filter((child) => cleanInside(child.innerText));
      if (children.length === 2) {
        add(children[0].innerText, children[1].innerText, 'label-value-block');
      }
      if (children.length > 2) {
        for (let index = 0; index < children.length - 1; index += 2) {
          add(children[index].innerText, children[index + 1].innerText, 'label-value-block');
        }
      }
    });

    document.querySelectorAll('li, p, div, span').forEach((node) => {
      const text = cleanInside(node.innerText);
      if (!text || text.length > 180) return;
      const match = text.match(/^([^:|]{2,80})\s*[:|]\s*(.{1,160})$/);
      if (match) add(match[1], match[2], 'inline');
    });

    return pairs;
  }).then((rawPairs) => {
    const pairs = [];
    const seen = new Set();
    rawPairs.forEach((pair) => {
      const before = pairs.length;
      addSpecPair(pairs, pair.label, pair.value, pair.source);
      if (pairs.length === before) return;
      const latest = pairs[pairs.length - 1];
      const key = `${latest.key}|${latest.value.toLowerCase()}`;
      if (seen.has(key)) pairs.pop();
      seen.add(key);
    });
    return pairs;
  });
}

function specsFromJsonLd(jsonLdItems) {
  const specs = {};
  const vehicles = jsonLdItems.filter((item) => {
    const type = Array.isArray(item['@type']) ? item['@type'].join(' ') : String(item['@type'] || '');
    return /vehicle|car|product/i.test(type);
  });

  const vehicle = vehicles[0] || {};
  const engine = vehicle.vehicleEngine || vehicle.engine || {};
  const offers = Array.isArray(vehicle.offers) ? vehicle.offers[0] : vehicle.offers || {};

  if (vehicle.brand) specs.brand = typeof vehicle.brand === 'object' ? vehicle.brand.name : vehicle.brand;
  if (vehicle.model) specs.model = vehicle.model;
  if (vehicle.vehicleModelDate) specs.year = vehicle.vehicleModelDate;
  if (offers.price) specs.price = offers.price;
  if (vehicle.mileageFromOdometer) {
    specs.mileage = typeof vehicle.mileageFromOdometer === 'object'
      ? vehicle.mileageFromOdometer.value
      : vehicle.mileageFromOdometer;
  }
  if (vehicle.vehicleTransmission) specs.transmission = vehicle.vehicleTransmission;
  if (vehicle.driveWheelConfiguration) specs.driveType = vehicle.driveWheelConfiguration;
  if (vehicle.fuelType) specs.fuelType = vehicle.fuelType;
  if (vehicle.color) specs.exteriorColor = vehicle.color;
  if (vehicle.vehicleInteriorColor) specs.interiorColor = vehicle.vehicleInteriorColor;
  if (vehicle.bodyType) specs.bodyStyle = vehicle.bodyType;
  if (engine.name) specs.engineType = engine.name;
  if (engine.engineDisplacement) specs.engineDisplacement = typeof engine.engineDisplacement === 'object'
    ? engine.engineDisplacement.value
    : engine.engineDisplacement;
  if (engine.enginePower) specs.horsepower = typeof engine.enginePower === 'object'
    ? engine.enginePower.value
    : engine.enginePower;

  return specs;
}

function buildSpecFields(specPairs, bodyText, jsonLdSpecs = {}) {
  const spec = (name) => findSpec(specPairs, SPEC_ALIASES[name] || []);
  const exteriorColorParts = splitColorParts(spec('exteriorColor') || jsonLdSpecs.exteriorColor || valueAfterLabel(bodyText, SPEC_ALIASES.exteriorColor));
  const interiorColorParts = splitColorParts(spec('interiorColor') || jsonLdSpecs.interiorColor || valueAfterLabel(bodyText, SPEC_ALIASES.interiorColor));
  const engineText = spec('engineType') || jsonLdSpecs.engineType || valueAfterLabel(bodyText, SPEC_ALIASES.engineType);
  const torqueText = spec('torque') || valueAfterLabel(bodyText, SPEC_ALIASES.torque);
  const carbonText = spec('carbonFiberExposure');
  const visibleCarbon = clean(`${carbonText} ${exteriorColorParts.first} ${spec('factoryExteriorColor')}`).toLowerCase();

  return {
    carType: spec('bodyStyle') || jsonLdSpecs.bodyStyle || valueAfterLabel(bodyText, SPEC_ALIASES.bodyStyle),
    fuelType: spec('fuelType') || jsonLdSpecs.fuelType || valueAfterLabel(bodyText, SPEC_ALIASES.fuelType),
    exteriorColor: exteriorColorParts.first,
    factoryExteriorColor: spec('factoryExteriorColor') || '',
    carbonFiberExposure: carbonText
      || (visibleCarbon.includes('exposed carbon') ? 'Exposed carbon fiber body panels' : '')
      || (visibleCarbon.includes('carbon fiber') ? 'Carbon fiber parts only' : ''),
    interiorColor: interiorColorParts.first,
    interiorColor2: spec('interiorColor2') || interiorColorParts.second,
    interiorMaterial: spec('interiorMaterial') || '',
    seatType: spec('seatType') || '',
    stitchingColor: spec('stitchingColor') || '',
    seatBeltColor: spec('seatBeltColor') || '',
    engineType: engineText,
    engineLayout: spec('engineLayout') || inferEngineLayout(engineText),
    engineDisplacement: spec('engineDisplacement') || jsonLdSpecs.engineDisplacement || inferDisplacement(engineText),
    cylinders: spec('cylinders') || extractNumberText(inferEngineLayout(engineText)),
    horsepower: spec('horsepower') || jsonLdSpecs.horsepower || '',
    torque: torqueText,
    torqueUnit: extractTorqueUnit(torqueText),
    topSpeed: spec('topSpeed') || '',
    acceleration0100: spec('acceleration0100') || '',
    productionUnits: spec('productionUnits') || '',
    transmission: spec('transmission') || jsonLdSpecs.transmission || '',
    driveType: spec('driveType') || jsonLdSpecs.driveType || '',
    mileage: spec('mileage') || jsonLdSpecs.mileage || '',
    price: spec('price') || jsonLdSpecs.price || '',
    msrp: spec('msrp') || ''
  };
}

function buildDescription(description, specPairs) {
  const cleanDescription = clean(description);
  const usefulSpecs = specPairs
    .filter((pair) => pair.label && pair.value)
    .filter((pair) => !/^(cookie|privacy|terms|share|menu|home|contact)$/i.test(pair.label))
    .slice(0, 45)
    .map((pair) => `${pair.label}: ${pair.value}`);

  if (!usefulSpecs.length) return cleanDescription;
  const specText = `Specifications:\n${usefulSpecs.join('\n')}`;
  return clean([cleanDescription, specText].filter(Boolean).join('\n\n'));
}

function imageHasTargetText(item, target) {
  const brand = clean(target.brand).toLowerCase();
  const modelWords = clean(target.model)
    .toLowerCase()
    .split(/\s+/)
    .filter((word) => word.length >= 3);
  const haystack = [item.url, item.alt, item.title, item.aria, item.contextText, item.href, item.classTrail]
    .join(' ')
    .toLowerCase();

  return Boolean(
    (brand && haystack.includes(brand)) ||
    modelWords.some((word) => haystack.includes(word))
  );
}

function imageHasConflictingBrand(item, target) {
  const targetBrand = clean(target.brand).toLowerCase();
  const haystack = [item.url, item.alt, item.title, item.aria, item.contextText, item.href].join(' ').toLowerCase();
  return KNOWN_BRANDS.some((brand) => {
    const normalizedBrand = brand.toLowerCase();
    if (!normalizedBrand || targetBrand.includes(normalizedBrand) || normalizedBrand.includes(targetBrand)) {
      return false;
    }
    return new RegExp(`\\b${flexibleTextPattern(normalizedBrand)}\\b`, 'i').test(haystack);
  });
}

function scoreImage(item, target) {
  const area = Math.max(item.width, 0) * Math.max(item.height, 0);
  const classTrail = item.classTrail.toLowerCase();
  const url = item.url.toLowerCase();
  let score = 0;

  if (item.visible) score += 25;
  score += Math.min(Math.round(area / 45000), 50);
  if (/(gallery|carousel|slider|swiper|photos|media|vehicle|listing|main)/i.test(classTrail)) score += 70;
  if (/(main|primary|hero|cover|gallery)/i.test(classTrail)) score += 25;
  if (imageHasTargetText(item, target)) score += 80;
  if (imageHasConflictingBrand(item, target)) score -= 160;
  if (/(related|similar|recommend|suggest|also|inventory|card|logo|avatar|icon|sprite|placeholder)/i.test(classTrail + ' ' + url)) score -= 120;
  if (item.width < 250 || item.height < 140) score -= 100;
  if (!/\.(jpg|jpeg|png|webp)(\?|#|$)/i.test(url)) score -= 10;

  return score;
}

async function extractImages(page, target) {
  const imageSelector = SELECTORS.images.join(',');
  const pageUrl = page.url();
  const rawImages = await page.$$eval(imageSelector, (images, baseUrl) => {
    return images.map((img) => {
      const srcset = img.getAttribute('srcset') || img.getAttribute('data-srcset') || '';
      const srcsetUrl = srcset.split(',').map((part) => part.trim().split(' ')[0]).filter(Boolean).pop();
      const src = img.getAttribute('data-full') ||
        img.getAttribute('data-large') ||
        img.getAttribute('data-original') ||
        img.getAttribute('data-zoom-image') ||
        img.currentSrc ||
        img.src ||
        img.getAttribute('data-src') ||
        img.getAttribute('data-lazy-src') ||
        srcsetUrl ||
        '';
      const rect = img.getBoundingClientRect();
      const link = img.closest('a');
      const context = img.closest('figure, li, article, section, div');
      const ancestors = [];
      let node = img;
      while (node && ancestors.length < 6) {
        if (node.id) ancestors.push(`#${node.id}`);
        if (node.className && typeof node.className === 'string') ancestors.push(`.${node.className}`);
        node = node.parentElement;
      }
      let url = '';
      try {
        url = new URL(src, baseUrl).href;
      } catch (_) {
        url = '';
      }
      return {
        url,
        width: img.naturalWidth || Number.parseInt(img.getAttribute('width') || '0', 10) || img.width || 0,
        height: img.naturalHeight || Number.parseInt(img.getAttribute('height') || '0', 10) || img.height || 0,
        renderedWidth: Math.round(rect.width || 0),
        renderedHeight: Math.round(rect.height || 0),
        visible: rect.width > 0 && rect.height > 0,
        alt: img.alt || '',
        title: img.title || '',
        aria: img.getAttribute('aria-label') || '',
        href: link ? link.href : '',
        contextText: context ? (context.innerText || '').slice(0, 300) : '',
        classTrail: ancestors.join(' ')
      };
    });
  }, pageUrl);

  const seen = new Set();
  const filtered = rawImages
    .filter((item) => item.url.startsWith('http'))
    .filter((item) => !/(logo|icon|sprite|avatar|placeholder|favicon|blank|transparent)/i.test(item.url))
    .filter((item) => !IMAGE_URL_MUST_INCLUDE || item.url.toLowerCase().includes(IMAGE_URL_MUST_INCLUDE))
    .filter((item) => !IMAGE_URL_EXCLUDE || !item.url.toLowerCase().includes(IMAGE_URL_EXCLUDE))
    .map((item) => ({
      ...item,
      width: item.width || item.renderedWidth,
      height: item.height || item.renderedHeight,
      score: scoreImage(item, target)
    }))
    .filter((item) => item.width === 0 || item.height === 0 || (item.width >= 250 && item.height >= 140))
    .filter((item) => item.score > -80)
    .filter((item) => {
      const dedupeKey = item.url.split('#')[0];
      if (seen.has(dedupeKey)) return false;
      seen.add(dedupeKey);
      return true;
    });

  const scoredByBest = [...filtered].sort((a, b) => b.score - a.score);
  const pickedThumbnail = Number.isInteger(THUMBNAIL_INDEX) && THUMBNAIL_INDEX >= 0
    ? filtered[THUMBNAIL_INDEX]
    : scoredByBest[0];

  const ordered = pickedThumbnail
    ? [pickedThumbnail, ...filtered.filter((item) => item.url !== pickedThumbnail.url)]
    : filtered;

  return ordered.slice(0, MAX_IMAGES).map((item) => item.url);
}

async function scrapeCarListing() {
  console.log(`[scraper] Opening source page: ${SOURCE_URL}`);
  const browser = await chromium.launch({ headless: process.env.HEADLESS !== 'false' });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });

  try {
    await page.goto(SOURCE_URL, { waitUntil: 'domcontentloaded', timeout: 60000 });
    await page.waitForLoadState('networkidle', { timeout: 20000 }).catch(() => {});
    await autoScroll(page);

    const bodyText = await page.locator('body').innerText();
    const title = await textFromSelectors(page, SELECTORS.title);
    const titleParts = parseTitle(title, bodyText);
    const specPairs = await collectSpecPairs(page);
    const jsonLdSpecs = specsFromJsonLd(await extractJsonLd(page));
    const specFields = buildSpecFields(specPairs, bodyText, jsonLdSpecs);

    const priceText = extractMoney(await textFromSelectors(page, SELECTORS.price), true)
      || extractMoney(specFields.price, true)
      || extractPrice(bodyText)
      || '0';
    const mileageText = await textFromSelectors(page, SELECTORS.mileage)
      || specFields.mileage
      || extractMileage(bodyText);
    const transmission = await textFromSelectors(page, SELECTORS.transmission)
      || specFields.transmission
      || valueAfterLabel(bodyText, ['Transmission'])
      || extractFirstMatch(bodyText, ['Automatic', 'Manual', 'CVT']);
    const driveType = await textFromSelectors(page, SELECTORS.driveType)
      || specFields.driveType
      || valueAfterLabel(bodyText, ['Drive Type', 'Drivetrain'])
      || extractFirstMatch(bodyText, ['AWD', 'RWD', 'FWD', '4WD']);
    const exteriorColor = sanitizeColor(await textFromSelectors(page, SELECTORS.exteriorColor))
      || sanitizeColor(specFields.exteriorColor)
      || sanitizeColor(valueAfterLabel(bodyText, ['Exterior Color', 'Exterior Colour', 'Exterior Paint', 'Paint Color', 'Paint Colour', 'Exterior']));
    const interiorColor = sanitizeColor(await textFromSelectors(page, SELECTORS.interiorColor))
      || sanitizeColor(specFields.interiorColor)
      || sanitizeColor(valueAfterLabel(bodyText, ['Interior Color', 'Interior Colour', 'Interior Trim', 'Interior']));
    const description = await textFromSelectors(page, SELECTORS.description)
      || valueAfterLabel(bodyText, ['Description', 'Overview'])
      || bodyText.slice(0, 1800);
    const imageUrls = await extractImages(page, titleParts);

    const payload = {
      brand: titleParts.brand,
      model: titleParts.model,
      year: titleParts.year,
      price: priceText,
      msrp: extractMoney(specFields.msrp, true),
      mileage: mileageText,
      mileageUnit: extractMileageUnit(mileageText),
      transmission: unknownIfEmpty(transmission),
      driveType: clean(driveType),
      carType: clean(specFields.carType),
      fuelType: clean(specFields.fuelType),
      exteriorColor: clean(exteriorColor),
      factoryExteriorColor: clean(specFields.factoryExteriorColor),
      carbonFiberExposure: clean(specFields.carbonFiberExposure),
      interiorColor: clean(interiorColor),
      interiorColor2: clean(specFields.interiorColor2),
      interiorMaterial: clean(specFields.interiorMaterial),
      seatType: clean(specFields.seatType),
      stitchingColor: clean(specFields.stitchingColor),
      seatBeltColor: clean(specFields.seatBeltColor),
      engineType: clean(specFields.engineType),
      engineLayout: clean(specFields.engineLayout),
      engineDisplacement: clean(specFields.engineDisplacement),
      cylinders: clean(specFields.cylinders),
      horsepower: clean(specFields.horsepower),
      torque: clean(specFields.torque),
      torqueUnit: clean(specFields.torqueUnit),
      topSpeed: clean(specFields.topSpeed),
      acceleration0100: clean(specFields.acceleration0100),
      productionUnits: clean(specFields.productionUnits),
      description: buildDescription(description, specPairs),
      images: imageUrls.map((url) => ({ url, category: 'exterior' })),
      extractedSpecs: specPairs,
      sourceUrl: SOURCE_URL
    };

    console.log('[scraper] Car data found:');
    console.log(JSON.stringify({
      ...payload,
      description: payload.description ? `${payload.description.slice(0, 500)}${payload.description.length > 500 ? '...' : ''}` : '',
      images: `${imageUrls.length} image URL(s)`,
      extractedSpecs: `${specPairs.length} spec pair(s)`
    }, null, 2));
    if (imageUrls[0]) console.log(`[scraper] Thumbnail candidate: ${imageUrls[0]}`);
    console.log(`[scraper] Found ${imageUrls.length} image URL(s). Backend will download them during import.`);

    await fs.writeFile('last-import-payload.json', JSON.stringify(payload, null, 2));
    return payload;
  } finally {
    await browser.close();
  }
}

async function importIntoLocalBackend(payload) {
  console.log(`[import] Sending car to local backend: ${LOCAL_IMPORT_ENDPOINT}`);
  const response = await fetch(LOCAL_IMPORT_ENDPOINT, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Import-Token': IMPORT_API_TOKEN
    },
    body: JSON.stringify(payload)
  });

  const result = await response.json().catch(() => ({}));
  if (!response.ok || !result.ok) {
    throw new Error(result.error || result.message || `Import failed with HTTP ${response.status}`);
  }

  console.log(`[import] Car imported successfully. ID: ${result.carId}`);
  console.log(`[import] Backend downloaded ${result.downloadedImages.length} image(s).`);
  if (result.failedImages.length) {
    console.log('[import] Some images failed:');
    console.log(JSON.stringify(result.failedImages, null, 2));
  }
  console.log(`[import] Open this local page: ${new URL(result.detailUrl, LOCAL_IMPORT_ENDPOINT).href}`);
}

(async () => {
  try {
    if (SOURCE_URL.includes('example.com')) {
      console.log('[setup] Change SOURCE_URL at the top of import-car.js, or run with SOURCE_URL set in your terminal.');
      process.exit(1);
    }
    console.log('[scraper] Scraping starts.');
    const payload = await scrapeCarListing();
    if (DRY_RUN) {
      console.log('[dry-run] Skipping backend import because DRY_RUN is enabled.');
      return;
    }
    await importIntoLocalBackend(payload);
  } catch (error) {
    console.error('[error]', error.message);
    console.error('[help] If a field is missing, edit the SELECTORS object at the top of import-car.js.');
    process.exit(1);
  }
})();
