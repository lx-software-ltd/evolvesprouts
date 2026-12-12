import assert from 'node:assert/strict';
import { describe, it } from 'node:test';

import {
  RETIRED_SECTION_KEBABS,
  isRetiredSection,
} from './scaffold-components.mjs';

describe('retired Figma sections', () => {
  it('refuses the five removed placeholder sections', () => {
    for (const kebab of RETIRED_SECTION_KEBABS) {
      assert.equal(isRetiredSection(kebab), true);
    }
    assert.equal(isRetiredSection('hero-banner'), false);
    assert.equal(isRetiredSection('footer'), false);
  });
});
