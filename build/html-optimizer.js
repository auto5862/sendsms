const fs = require('fs');
const path = require('path');
const { minify } = require('html-minifier-terser');

const INPUT_FILE = path.join(__dirname, '..', 'index.html');
const OUTPUT_DIR = path.join(__dirname, '..', 'dist');
const OUTPUT_FILE = path.join(OUTPUT_DIR, 'index.html');

// Ensure output directory exists
if (!fs.existsSync(OUTPUT_DIR)) {
  fs.mkdirSync(OUTPUT_DIR, { recursive: true });
}

// Create optimized HTML
async function createOptimizedHTML() {
  try {
    console.log('Reading HTML file...');
    const htmlContent = fs.readFileSync(INPUT_FILE, 'utf8');
    
    console.log('Creating optimized HTML...');
    
    // Replace external CSS with local optimized version
    let optimizedHTML = htmlContent.replace(
      /<link[^>]*href="https:\/\/cdn\.jsdelivr\.net\/npm\/@picocss\/pico@1\/css\/pico\.min\.css"[^>]*>/g,
      '<link rel="stylesheet" href="styles.min.css">'
    );
    
    // Replace inline JavaScript with external reference
    optimizedHTML = optimizedHTML.replace(
      /<script[^>]*>[\s\S]*?<\/script>/gi,
      '<script src="app.min.js" defer></script>'
    );
    
    // Add performance optimizations
    const performanceOptimizations = `
    <link rel="preload" href="styles.min.css" as="style">
    <link rel="preload" href="app.min.js" as="script">
    <meta http-equiv="X-Content-Type-Options" content="nosniff">
    <meta http-equiv="X-Frame-Options" content="DENY">
    <meta http-equiv="X-XSS-Protection" content="1; mode=block">
    `;
    
    optimizedHTML = optimizedHTML.replace(
      /<head>/,
      `<head>${performanceOptimizations}`
    );
    
    // Minify HTML
    const minifiedHTML = await minify(optimizedHTML, {
      collapseWhitespace: true,
      removeComments: true,
      removeRedundantAttributes: true,
      removeScriptTypeAttributes: true,
      removeStyleLinkTypeAttributes: true,
      useShortDoctype: true,
      minifyCSS: false, // Already minified
      minifyJS: false   // Already minified
    });
    
    // Write optimized HTML
    fs.writeFileSync(OUTPUT_FILE, minifiedHTML);
    
    console.log(`Optimized HTML saved to ${OUTPUT_FILE}`);
    console.log(`Original size: ${(htmlContent.length / 1024).toFixed(2)} KB`);
    console.log(`Optimized size: ${(minifiedHTML.length / 1024).toFixed(2)} KB`);
    console.log(`Reduction: ${((1 - minifiedHTML.length / htmlContent.length) * 100).toFixed(2)}%`);
    
  } catch (error) {
    console.error('Error optimizing HTML:', error);
  }
}

createOptimizedHTML();