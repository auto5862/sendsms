const fs = require('fs');
const path = require('path');
const { minify } = require('terser');

const INPUT_FILE = path.join(__dirname, '..', 'index.html');
const OUTPUT_DIR = path.join(__dirname, '..', 'dist');
const OUTPUT_FILE = path.join(OUTPUT_DIR, 'app.min.js');

// Ensure output directory exists
if (!fs.existsSync(OUTPUT_DIR)) {
  fs.mkdirSync(OUTPUT_DIR, { recursive: true });
}

// Extract JavaScript from HTML
function extractJavaScript(htmlContent) {
  const scriptRegex = /<script[^>]*>([\s\S]*?)<\/script>/gi;
  const scripts = [];
  let match;
  
  while ((match = scriptRegex.exec(htmlContent)) !== null) {
    scripts.push(match[1]);
  }
  
  return scripts.join('\n');
}

// Optimize JavaScript
async function optimizeJavaScript() {
  try {
    console.log('Reading HTML file...');
    const htmlContent = fs.readFileSync(INPUT_FILE, 'utf8');
    
    console.log('Extracting JavaScript...');
    const jsCode = extractJavaScript(htmlContent);
    
    if (!jsCode.trim()) {
      console.log('No JavaScript found in HTML');
      return;
    }
    
    console.log('Optimizing JavaScript...');
    const result = await minify(jsCode, {
      compress: {
        drop_console: false,
        drop_debugger: true,
        pure_funcs: ['console.log']
      },
      mangle: {
        toplevel: true
      },
      format: {
        comments: false
      }
    });
    
    // Write optimized JavaScript
    fs.writeFileSync(OUTPUT_FILE, result.code);
    
    console.log(`JavaScript optimized and saved to ${OUTPUT_FILE}`);
    console.log(`Original size: ${(jsCode.length / 1024).toFixed(2)} KB`);
    console.log(`Optimized size: ${(result.code.length / 1024).toFixed(2)} KB`);
    console.log(`Reduction: ${((1 - result.code.length / jsCode.length) * 100).toFixed(2)}%`);
    
  } catch (error) {
    console.error('Error optimizing JavaScript:', error);
  }
}

optimizeJavaScript();