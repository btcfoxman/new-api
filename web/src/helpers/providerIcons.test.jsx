import { expect, test } from 'bun:test';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import PixVerseColor from '@lobehub/icons/es/PixVerse/components/Color';
import Midjourney from '@lobehub/icons/es/Midjourney/components/Mono';
import KlingColor from '@lobehub/icons/es/Kling/components/Color';

test('catalog brand identifiers render SVG provider and model icons', () => {
  // Import the same leaf SVG components without evaluating unrelated avatar
  // widgets, whose React 19 dependency is removed by the production bundler.
  for (const Component of [PixVerseColor, Midjourney, KlingColor]) {
    const markup = renderToStaticMarkup(<Component size={24} />);
    expect(markup).toContain('<svg');
    expect(markup).toContain('viewBox=');
  }
});
