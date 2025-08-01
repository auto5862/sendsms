const fs = require('fs');
const path = require('path');
const https = require('https');
const CleanCSS = require('clean-css');

const CSS_URL = 'https://cdn.jsdelivr.net/npm/@picocss/pico@1/css/pico.min.css';
const OUTPUT_DIR = path.join(__dirname, '..', 'dist');
const OUTPUT_FILE = path.join(OUTPUT_DIR, 'styles.min.css');

// Ensure output directory exists
if (!fs.existsSync(OUTPUT_DIR)) {
  fs.mkdirSync(OUTPUT_DIR, { recursive: true });
}

// Download and optimize CSS
function downloadAndOptimizeCSS() {
  console.log('Downloading CSS from CDN...');
  
  https.get(CSS_URL, (res) => {
    let data = '';
    
    res.on('data', (chunk) => {
      data += chunk;
    });
    
    res.on('end', () => {
      console.log('CSS downloaded, optimizing...');
      
      // Optimize CSS
      const cleanCSS = new CleanCSS({
        level: 2,
        format: 'keep-breaks',
        compatibility: 'ie9'
      });
      
      const result = cleanCSS.minify(data);
      
      // Write optimized CSS
      fs.writeFileSync(OUTPUT_FILE, result.styles);
      
      console.log(`CSS optimized and saved to ${OUTPUT_FILE}`);
      console.log(`Original size: ${(data.length / 1024).toFixed(2)} KB`);
      console.log(`Optimized size: ${(result.styles.length / 1024).toFixed(2)} KB`);
      console.log(`Reduction: ${((1 - result.styles.length / data.length) * 100).toFixed(2)}%`);
    });
  }).on('error', (err) => {
    console.error('Error downloading CSS:', err.message);
  });
}

downloadAndOptimizeCSS();