import { expect, test } from '@playwright/test';

const base = process.env.CONTOSO_TEST_URL;
if (!base || !/^http:\/\/127\.0\.0\.1:\d+$/.test(base)) {
  throw new Error('Run npm run test:browser to start the loopback frontend and fixture.');
}

test.use({ serviceWorkers: 'block' });

test.beforeEach(async ({ page }) => {
  await page.route('**/*', async route => {
    if (new URL(route.request().url()).origin !== base) {
      await route.abort();
      return;
    }

    // Keep redirect responses from bypassing the first-request route check.
    const response = await route.fetch({ maxRedirects: 0, timeout: 5000 });
    if (response.status() >= 300 && response.status() < 400 && response.headers().location) {
      await route.abort();
      return;
    }
    await route.fulfill({ response });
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
  await expect(main.getByRole('link', { name: 'Create New' })).toBeFocused();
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

test('browser fixture does not follow the frontend root redirect', async ({ page }) => {
  await expect(page.goto(`${base}/`)).rejects.toThrow('net::ERR_FAILED');
});

test('Production loads local vendor fallbacks when CDN requests fail', async ({ page }) => {
  test.skip(process.env.CONTOSO_TEST_ENVIRONMENT !== 'Production', 'Requires the Production asset configuration.');

  const pageErrors: string[] = [];
  page.on('pageerror', error => pageErrors.push(error.message));
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(`${base}/Students/Create`);

  const runtime = await page.evaluate(() => {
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
  });

  expect(runtime).toEqual({
    jqueryVersion: '3.8.0',
    bootstrapModal: 'function',
    validator: 'function',
    unobtrusive: 'object',
    skipLinkPosition: 'absolute',
  });

  await page.getByRole('button', { name: 'Toggle navigation' }).click();
  await expect(page.locator('.navbar-collapse')).toHaveClass(/in/);
  expect(pageErrors).toEqual([]);
});
