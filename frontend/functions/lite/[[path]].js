// /lite/* — see edge/lite/index.js.
import { lite } from '../../edge/lite/index.js';

export function onRequest(context) {
  return lite(context.request, context);
}
