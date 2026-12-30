/**
 * The API's own address, behind the edge gateway. Shared by the browser, which
 * uses it only when the gateway fails, and by the gateway itself.
 * public/sw.js is a plain script and has to repeat it.
 */
export const API_ORIGIN = 'https://tayari-api.187.127.117.167.sslip.io';
