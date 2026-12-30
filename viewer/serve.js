// 操作ページを自分のPCで開くための小さなサーバー。  node viewer/serve.js [ポート番号]
const http = require('http');
const fs = require('fs');
const path = require('path');

const ROOT = path.join(__dirname, '..');
const OPEN = ['viewer', 'models']; // この2つのフォルダだけを見せる
const TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.png': 'image/png',
  '.glb': 'model/gltf-binary',
  '.usdz': 'model/vnd.usdz+zip',
};

function answer(request, response) {
  const url = request.url.split('?')[0];
  if (url === '/' || url === '/viewer') {
    response.writeHead(302, { location: '/viewer/' });
    return response.end();
  }
  const file = find(url);
  if (!file) {
    response.writeHead(404);
    return response.end();
  }
  response.writeHead(200, {
    'content-type': TYPES[path.extname(file)] || 'application/octet-stream',
    'content-length': fs.statSync(file).size,
    'cache-control': 'no-cache',
  });
  fs.createReadStream(file).pipe(response);
}

// アドレスからファイルの場所を求める。見せるフォルダの外や、ないファイルなら null
function find(url) {
  try {
    const file = path.join(ROOT, decodeURIComponent(url), url.endsWith('/') ? 'index.html' : '');
    const allowed = OPEN.some((folder) => file.startsWith(path.join(ROOT, folder) + path.sep));
    return allowed && fs.statSync(file).isFile() ? file : null;
  } catch {
    return null;
  }
}

module.exports = { answer };

if (require.main === module) {
  const port = Number(process.argv[2]) || 8080;
  const server = http.createServer(answer);
  server.on('error', (error) => {
    console.error(
      error.code === 'EADDRINUSE'
        ? `ポート ${port} は使用中です。別の番号を付けてください(例: npm start -- 8090)`
        : error.message,
    );
    process.exit(1);
  });
  server.listen(port, 'localhost', () =>
    console.log(`http://localhost:${port}/viewer/ を開いてください(終わるときは Ctrl+C)`),
  );
}
