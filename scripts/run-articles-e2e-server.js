/* Serve real static assets without seeding or rewriting any publication records. */
const { spawn } = require('child_process');
const fs = require('fs');
const path = require('path');

const root = path.resolve(__dirname, '..');
const virtualenv = path.join(root, 'venv', process.platform === 'win32' ? 'Scripts/python.exe' : 'bin/python');
const python = process.env.YTR_PYTHON || (fs.existsSync(virtualenv) ? virtualenv : 'python');
const port = process.env.YTR_E2E_PORT || '8799';
const server = spawn(python, ['manage.py', 'runserver', `127.0.0.1:${port}`, '--noreload'], {
  cwd: root, stdio: 'inherit', windowsHide: true,
});
server.on('error', error => { console.error(error.message); process.exit(1); });
server.on('exit', code => process.exit(code || 0));
process.on('SIGTERM', () => server.kill());
process.on('SIGINT', () => server.kill());
