/**
 * Runs before anything else on the page, so it is written in the JavaScript
 * every browser since 1999 understands: no const, no arrow functions, nothing
 * the oldest phone browser could choke on.
 *
 * Browsers that cannot run this app are sent to the simple version (/lite)
 * instead of being shown a page that looks loaded but does nothing. The test is
 * the floor the app is compiled for (see "browserslist" in package.json):
 * ES modules, fetch, Promise and Array.prototype.flat — Chrome 69, Safari 12,
 * Firefox 62. Proxy browsers (Opera Mini, UC Mini) and KaiOS feature phones go
 * to /lite too: they may pass the test, but a WebGL map driven by a D-pad
 * through a proxy is not a warning anyone can use.
 *
 * A browser that passes but still fails — an engine quirk nobody tested — is
 * caught by the second half: if a script error fires and the app has not
 * started (Navbar sets data-ready) after eight seconds, a banner offers /lite.
 * "?full=1" skips the redirect for anyone who wants the full site regardless.
 *
 * It also shims globalThis (Chrome 70, Safari 12.0 lack it). Next.js ships its
 * own polyfills for the other newer built-ins the bundle uses — .at(), .flat(),
 * Object.fromEntries, Object.hasOwn — but not that one, and this runs before
 * any bundle does.
 */
export const GATE_SCRIPT = `(function(){
var w=window,d=document,ua=navigator.userAgent||'';
if(/[?&]full=1/.test(location.search))return;
var s=d.createElement('script');
var ok=('noModule' in s)&&('fetch' in w)&&('Promise' in w)&&!!Array.prototype.flat;
var proxy=/Opera Mini|OPiOS|UCWEB|UCBrowser\\/[^ ]* ?Mini|KAIOS/i.test(ua)||!!w.operamini;
if(!ok||proxy){location.replace('/lite');return;}
if(typeof globalThis==='undefined'){w.globalThis=w;}
var failed=false;
w.addEventListener('error',function(){failed=true;},true);
setTimeout(function(){
if(d.documentElement.getAttribute('data-ready')||!failed)return;
var b=d.createElement('div');
b.setAttribute('role','alert');
b.style.cssText='position:fixed;left:0;right:0;top:0;z-index:99999;padding:12px 16px;background:#23211c;color:#fff;font:15px/1.4 sans-serif';
b.innerHTML='This page did not load properly on this browser. <a href="/lite" style="color:#fff;font-weight:bold">Open the simple version</a>';
d.body.appendChild(b);
},8000);
})();`;
