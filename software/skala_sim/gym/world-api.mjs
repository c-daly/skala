// The visible page keeps its browser storage. A peer frame only talks to its
// own loopback Gazebo HTTP server, which retains its normal origin checks.
const gymPorts = new Set(['18768','18771','18772','18773','18778']);
const routes = new Set(['state','start','stop','place','camera','action','configure']);

export async function requestWorld(path, payload, keepalive = false) {
  if (!routes.has(path)) throw new Error('Unknown gym request.');
  const options = {cache:'no-store', keepalive};
  if (payload !== undefined) Object.assign(options, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload)});
  const response = await fetch('/api/gym/' + path, options);
  if (!response.headers.get('content-type')?.includes('application/json')) throw new Error('Gazebo gym is unavailable.');
  const data = await response.json();
  if (!response.ok) throw Object.assign(new Error(data.error || 'Gazebo request failed.'), {status:response.status});
  return data;
}

export function serveParent() {
  let session = null;
  window.addEventListener('message', async event => {
    if (event.origin === 'null') return;
    const origin = new URL(event.origin);
    const port = event.ports[0], {path, payload} = event.data ?? {};
    if (!port || event.source !== parent || parent === window || origin.hostname !== location.hostname ||
        !['localhost','127.0.0.1'].includes(origin.hostname) || origin.protocol !== location.protocol ||
        !gymPorts.has(origin.port) || !routes.has(path)) return;
    try {
      const data = await requestWorld(path, payload);
      if (path === 'start') session = data.session;
      if (path === 'stop') session = null;
      port.postMessage({data});
    } catch (error) { port.postMessage({error:error.message,status:error.status}); }
    finally { port.close(); }
  });
  window.addEventListener('pagehide', () => {
    if (session) requestWorld('stop', {session}, true).catch(() => {});
  });
}

export async function connectWorld(port) {
  if (port === location.port) return {request:requestWorld, close() {}};
  if (!gymPorts.has(port) || !gymPorts.has(location.port) || !['localhost','127.0.0.1'].includes(location.hostname))
    throw new Error('Layout switching requires a local Gazebo gym.');
  const url = new URL('/world-api.html', location.origin);
  url.port = port;
  const frame = document.createElement('iframe');
  frame.hidden = true;
  frame.src = url.href;
  try {
    await new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error('The selected Gazebo world is unavailable.')), 6000);
      frame.onload = () => { clearTimeout(timer); resolve(); };
      frame.onerror = () => { clearTimeout(timer); reject(new Error('Cannot load the selected Gazebo world.')); };
      document.body.append(frame);
    });
  } catch (error) { frame.remove(); throw error; }
  function request(path, payload) {
    return new Promise((resolve, reject) => {
      const channel = new MessageChannel();
      const timer = setTimeout(() => { channel.port1.close(); reject(new Error('The selected Gazebo world did not respond.')); }, path === 'state' ? 6000 : 30000);
      channel.port1.onmessage = ({data}) => {
        clearTimeout(timer); channel.port1.close();
        if (data.error) reject(Object.assign(new Error(data.error), {status:data.status}));
        else resolve(data.data);
      };
      frame.contentWindow.postMessage({path,payload}, url.origin, [channel.port2]);
    });
  }
  return {request, close:() => frame.remove()};
}
