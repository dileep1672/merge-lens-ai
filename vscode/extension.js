const vscode = require('vscode');
const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');
const run = require('node:util').promisify(require('node:child_process').execFile);

async function preview() {
  const doc = vscode.window.activeTextEditor?.document;
  if (!vscode.workspace.isTrusted || !doc || doc.uri.scheme !== 'file' || doc.isDirty)
    throw Error('Open a saved local file in a trusted workspace.');
  const exe = vscode.workspace.getConfiguration('mergeLens').get('executable');
  if (!exe || !path.isAbsolute(exe))
    throw Error('Set mergeLens.executable to the full path returned by which merge-lens.');
  const version = doc.version;
  const mode = await vscode.window.showQuickPick(['Local Ollama · qwen2.5-coder:1.5b', 'ours', 'theirs'],
    {title:'Preview only · Ollama receives conflict blocks and nearby context'});
  if (!mode) return;
  const options = mode.startsWith('Local') ? ['--model','qwen2.5-coder:1.5b'] : ['--choose',mode];
  const dir = await fs.mkdtemp(path.join(os.tmpdir(),'merge-lens-'));
  const out = path.join(dir,'candidate');
  try {
    await run(exe,[doc.fileName,...options,'--out',out],
      {cwd:dir,timeout:150000,maxBuffer:12*1024*1024,env:{...process.env,PYTHONSAFEPATH:'1',PYTHONPATH:''}});
    if (doc.isClosed || doc.isDirty || doc.version !== version)
      throw Error('File changed during preview. Run again.');
    const content = await fs.readFile(out,'utf8');
    const suggestion = await vscode.workspace.openTextDocument({language:doc.languageId,content});
    await vscode.commands.executeCommand('vscode.diff',doc.uri,suggestion.uri,'Merge Lens · Original ↔ Unsaved candidate');
  } finally {
    await fs.rm(dir,{recursive:true,force:true});
  }
}

exports.activate = context => {
  context.subscriptions.push(vscode.commands.registerCommand('mergeLens.preview',async()=>{
    try { await preview(); }
    catch (e) {
      vscode.window.showErrorMessage(e.code==='ENOENT' ? 'Check the executable path and confirm the file contains conflict markers.' :
        e.stderr?.slice(0,300) || e.message);
    }
  }));
};
