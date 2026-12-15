import { expect, test } from 'bun:test';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { PixVerse, Midjourney, Kling } from '@lobehub/icons';

test('catalog brand identifiers render SVG provider and model icons', () => {
  for (const Component of [PixVerse.Color, Midjourney, Kling.Color]) {
    const markup = renderToStaticMarkup(<Component size={24} />);
    expect(markup).toContain('<svg');
    expect(markup).toContain('viewBox=');
  }
});
