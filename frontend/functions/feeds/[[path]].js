// Weather, river and terrain data for the API: see edge/feeds.js.
import { handleFeed } from '../../edge/feeds.js';

export function onRequest(context) {
  return handleFeed(context.request, context);
}
