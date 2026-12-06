import { describe, expect, it } from 'vitest'

import { manualInstall } from './InstallHint'

const UA = {
  androidChrome:
    'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36',
  iPadOS:
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Safari/605.1.15',
  iPhone:
    'Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1',
  macChrome:
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',
  macFirefox:
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:133.0) Gecko/20100101 Firefox/133.0',
  macSafari:
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Safari/605.1.15',
  windowsEdge:
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0',
}

describe('manualInstall', () => {
  it('explains the Share sheet on iPhone and on iPad, which reports a Mac user agent', () => {
    expect(manualInstall(UA.iPhone, 5)).toBe('ios')
    expect(manualInstall(UA.iPadOS, 5)).toBe('ios')
  })

  it('explains Add to Dock in Safari on a Mac', () => {
    expect(manualInstall(UA.macSafari, 0)).toBe('mac-safari')
  })

  it('leaves Chromium browsers to their own install prompt', () => {
    expect(manualInstall(UA.macChrome, 0)).toBeNull()
    expect(manualInstall(UA.windowsEdge, 0)).toBeNull()
    expect(manualInstall(UA.androidChrome, 5)).toBeNull()
  })

  it('says nothing where the browser cannot install', () => {
    expect(manualInstall(UA.macFirefox, 0)).toBeNull()
  })
})
