# LuxAuto Playwright Importer

This tool opens one source car listing page, extracts car data and image URLs, then sends everything to your local LuxAuto backend.

## Files

- `tools/importer/import-car.js` - reusable Playwright scraper.
- `tools/importer/package.json` - Node dependencies and run scripts.
- Backend endpoint added in Flask: `POST /admin/import-car`.

## Install

From the project folder:

```powershell
cd "C:\Users\User\Desktop\LuxAuto - CGM Group\LuxAuto\tools\importer"
npm.cmd install
npm.cmd run install-browsers
```

If your project is moved later, use the new path that ends with `LuxAuto\tools\importer`.

## Run

Start the Flask app first:

```powershell
cd "C:\Users\User\Desktop\LuxAuto - CGM Group\LuxAuto"
python run.py
```

Then open a second terminal:

```powershell
cd "C:\Users\User\Desktop\LuxAuto - CGM Group\LuxAuto\tools\importer"
$env:SOURCE_URL="https://source-website.com/the-car-listing-page"
$env:LOCAL_IMPORT_ENDPOINT="http://127.0.0.1:5000/admin/import-car"
$env:IMPORT_API_TOKEN="local-import-token"
npm.cmd run import
```

## What To Change For A Different Website

Open `import-car.js` and edit the `SELECTORS` object near the top.

Change these when a field is missing:

- `title`
- `price`
- `mileage`
- `transmission`
- `driveType`
- `exteriorColor`
- `interiorColor`
- `description`
- `images`

The importer also scans specification tables, definition lists, and label/value blocks automatically. It tries to import:

- engine type, layout, displacement, cylinders, horsepower, torque, top speed, acceleration
- production units / number built
- exterior color, factory paint name, exposed carbon fiber notes
- interior color, secondary interior color, material, seat type, stitching, seat belts
- body style, fuel type, transmission, drive type, mileage, MSRP

If the source website has many wrong page images, make the image selector more specific. Gallery selectors are usually best, for example:

```js
images: ['.vehicle-gallery img', '.swiper-slide img']
```

You can preview without importing:

```powershell
$env:DRY_RUN="true"
npm.cmd run import
```

Useful image controls:

```powershell
$env:THUMBNAIL_INDEX="1"
$env:MAX_IMAGES="25"
$env:IMAGE_URL_EXCLUDE="logo"
```

For example, if the source website stores the price in:

```html
<div class="car-price">$120,000</div>
```

Then set:

```js
price: ['.car-price']
```

## Import Security

The backend expects this header:

```text
X-Import-Token: local-import-token
```

For a stronger token, set the same value in both terminals:

```powershell
$env:IMPORT_API_TOKEN="choose-a-long-random-token"
```

## Notes

- The scraper is reusable; only change `SOURCE_URL` and selectors.
- Missing fields are saved as `Unknown` or empty values.
- Missing prices are saved as `0`.
- The best gallery image becomes the main thumbnail.
- The rest of the images are saved as exterior supporting images.
- The backend downloads the image URLs and stores them in `app/static/uploads`.
