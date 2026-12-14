import { expect, test } from '@playwright/test';

const base = process.env.CONTOSO_TEST_URL;
if (!base || !/^http:\/\/127\.0\.0\.1:\d+$/.test(base)) {
  throw new Error('Run npm run test:browser to start the loopback frontend and fixture.');
}
const applicationOrigin = new URL(base).origin;

test.use({ serviceWorkers: 'block' });

test.beforeEach(async ({ page }) => {
  await page.route('**/*', async route => {
    if (new URL(route.request().url()).origin !== applicationOrigin) {
      await route.fulfill({ status: 503, contentType: 'text/plain', body: 'CDN unavailable' });
      return;
    }
    await route.continue();
  });
});

test('student search renders unpaged results and opens student details', async ({ page }) => {
  await page.goto(`${base}/Index`);
  const campus = page.locator('img[src="/images/campus.svg"]');
  await expect(campus).toBeVisible();
  await expect(campus).not.toHaveJSProperty('naturalWidth', 0);
  await page.getByRole('link', { name: 'Students', exact: true }).click();
  const main = page.getByRole('main');
  await expect(main.getByRole('heading', { name: 'Students', level: 1 })).toBeVisible();
  await page.keyboard.press('Tab');
  const skipLink = page.getByRole('link', { name: 'Skip to main content' });
  await expect(skipLink).toBeFocused();
  await expect(skipLink).toBeInViewport();
  await skipLink.click({ trial: true });
  await page.keyboard.press('Enter');
  await expect(main).toBeFocused();
  await page.keyboard.press('Tab');
  if (process.env.CONTOSO_TEST_ENVIRONMENT === 'Development') {
    await expect(main.getByRole('link', { name: 'Create New' })).toBeFocused();
  } else {
    await expect(main.getByRole('textbox', { name: 'Find by name:', exact: true })).toBeFocused();
    await expect(main.getByRole('link', { name: 'Create New' })).toHaveCount(0);
    await expect(main.getByRole('link', { name: 'Edit', exact: true })).toHaveCount(0);
    await expect(main.getByRole('link', { name: 'Delete', exact: true })).toHaveCount(0);
  }
  await expect(page.getByRole('link', { name: 'Next', exact: true })).toBeVisible();

  const search = main.getByRole('textbox', { name: 'Find by name:', exact: true });
  await search.fill('Learner');
  await search.press('Enter');
  const student = page.getByRole('row', { name: /Learner Fixture/ });
  await expect(student).toBeVisible();
  await expect(page.getByRole('link', { name: 'Next', exact: true })).toHaveCount(0);
  await student.getByRole('link', { name: 'Details', exact: true }).click();
  await expect(main.getByRole('heading', { name: 'Details', level: 1 })).toBeVisible();
  await expect(page.getByText('Learner', { exact: true })).toBeVisible();
  await expect(page.getByText('Fixture', { exact: true })).toBeVisible();

  await page.getByRole('link', { name: 'Back to List', exact: true }).click();
  await search.fill('Missing');
  await page.getByRole('button', { name: 'Search', exact: true }).click();
  await expect(page.getByText('No data', { exact: true })).toBeVisible();
  await expect(student).toHaveCount(0);
});

test('browser fixture keeps the frontend root on loopback', async ({ page }) => {
  const redirectResponse = await page.request.get(`${base}/`, { maxRedirects: 0 });
  expect(redirectResponse.status()).toBe(302);
  const location = redirectResponse.headers().location;
  expect(location).toBeDefined();
  if (!location) {
    throw new Error('The frontend root redirect did not include a Location header.');
  }
  const redirectTarget = new URL(location, base);
  expect(redirectTarget.origin).toBe(applicationOrigin);
  expect(redirectTarget.pathname).toBe('/Index');

  const response = await page.goto(`${base}/Index`);
  expect(response?.status()).toBe(200);
  expect(new URL(page.url()).origin).toBe(base);
  await expect(page.locator('img[src="/images/campus.svg"]')).toBeVisible();
});

test('Production loads local vendor fallbacks when CDN requests fail', async ({ page }) => {
  test.skip(process.env.CONTOSO_TEST_ENVIRONMENT !== 'Production', 'Requires the Production asset configuration.');

  const pageErrors: string[] = [];
  const consoleErrors: string[] = [];
  const assetTraffic: string[] = [];
  const cdnResponses = new Map<string, number>();
  const expectedCdnUrls = [
    'https://cdn.jsdelivr.net/npm/bootstrap@3.4.1/dist/css/bootstrap.min.css',
    'https://cdn.jsdelivr.net/npm/jquery@3.8.0/dist/jquery.min.js',
    'https://cdn.jsdelivr.net/npm/bootstrap@3.4.1/dist/js/bootstrap.min.js',
  ];
  page.on('pageerror', error => pageErrors.push(error.message));
  page.on('console', message => {
    if (message.type() === 'error') {
      consoleErrors.push(message.text());
    }
  });
  page.on('request', request => {
    const url = request.url();
    if (/cdn\.jsdelivr\.net|ajax\.aspnetcdn\.com|\/lib\/(jquery|bootstrap)|\/css\/site\.min\.css/.test(url)) {
      assetTraffic.push(`request ${url}`);
    }
  });
  page.on('response', response => {
    const url = response.url();
    if (/cdn\.jsdelivr\.net|ajax\.aspnetcdn\.com|\/lib\/(jquery|bootstrap)|\/css\/site\.min\.css/.test(url)) {
      const headers = response.headers();
      assetTraffic.push(
        `response ${response.status()} ${headers['content-length'] ?? 'unknown'} bytes ${url}`,
      );
    }
    if (/^https:\/\/(?:cdn\.jsdelivr\.net|ajax\.aspnetcdn\.com)\//.test(url)) {
      cdnResponses.set(url, response.status());
    }
  });
  page.on('requestfailed', request => {
    const url = request.url();
    if (/cdn\.jsdelivr\.net|ajax\.aspnetcdn\.com|\/lib\/(jquery|bootstrap)|\/css\/site\.min\.css/.test(url)) {
      assetTraffic.push(`failed ${request.failure()?.errorText} ${url}`);
    }
  });
  await page.setViewportSize({ width: 390, height: 844 });
  const navigationResponse = await page.goto(`${base}/Students`);

  try {
    expect([...cdnResponses.keys()].sort()).toEqual(expectedCdnUrls.sort());
    expect([...cdnResponses.values()]).toEqual(expectedCdnUrls.map(() => 503));

    await expect.poll(() => page.evaluate(() => {
      type JQueryFallbackSurface = {
        fn?: { jquery?: string; modal?: unknown };
        validator?: { unobtrusive?: unknown };
      };
      const jquery = (window as Window & { jQuery?: JQueryFallbackSurface }).jQuery;
      const skipLink = document.querySelector('.skip-link');
      return {
        jqueryVersion: jquery?.fn?.jquery,
        bootstrapModal: typeof jquery?.fn?.modal,
        validator: typeof jquery?.validator,
        unobtrusive: typeof jquery?.validator?.unobtrusive,
        skipLinkPosition: skipLink ? getComputedStyle(skipLink).position : null,
      };
    }), { timeout: 10_000 }).toEqual({
      jqueryVersion: '3.8.0',
      bootstrapModal: 'function',
      validator: 'undefined',
      unobtrusive: 'undefined',
      skipLinkPosition: 'absolute',
    });
  } catch (error) {
    console.error('Production fallback diagnostics:', JSON.stringify({
      navigationStatus: navigationResponse?.status(),
      finalUrl: page.url(),
      pageErrors,
      consoleErrors,
      assetTraffic,
      cdnResponses: [...cdnResponses.entries()],
      surface: await page.evaluate(() => {
        const jquery = (window as Window & { jQuery?: { fn?: { jquery?: string } } }).jQuery;
        const skipLink = document.querySelector('.skip-link');
        return {
          jqueryVersion: jquery?.fn?.jquery,
          skipLinkPosition: skipLink ? getComputedStyle(skipLink).position : null,
          scripts: [...document.scripts].map(script => ({
            src: script.src,
            hasErrorHandler: script.hasAttribute('onerror'),
          })),
          stylesheets: [...document.querySelectorAll('link[rel="stylesheet"]')].map(link => ({
            href: (link as HTMLLinkElement).href,
          })),
        };
      }),
    }));
    throw error;
  }

  await page.getByRole('button', { name: 'Toggle navigation' }).click();
  const menu = page.locator('.navbar-collapse');
  await expect(menu).toHaveClass(/\bin\b/);
  await expect(menu).toBeVisible();
  expect(pageErrors).toEqual([]);
});
