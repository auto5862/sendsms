const express = require('express');
const axios = require('axios');
const bodyParser = require('body-parser');
const compression = require('compression');
const helmet = require('helmet');
const rateLimit = require('express-rate-limit');
const slowDown = require('express-slow-down');
const cors = require('cors');
const path = require('path');

const app = express();
const PORT = process.env.PORT || 3000;

// Performance optimizations
app.use(compression()); // Enable gzip compression
app.use(helmet({
  contentSecurityPolicy: {
    directives: {
      defaultSrc: ["'self'"],
      styleSrc: ["'self'", "'unsafe-inline'"],
      scriptSrc: ["'self'"],
      imgSrc: ["'self'", "data:", "https:"],
    },
  },
  hsts: {
    maxAge: 31536000,
    includeSubDomains: true,
    preload: true
  }
}));

// CORS configuration
app.use(cors({
  origin: process.env.NODE_ENV === 'production' ? false : true,
  credentials: true
}));

// Rate limiting
const limiter = rateLimit({
  windowMs: 15 * 60 * 1000, // 15 minutes
  max: 100, // limit each IP to 100 requests per windowMs
  message: 'Too many requests from this IP, please try again later.',
  standardHeaders: true,
  legacyHeaders: false,
});

// Slow down repeated requests
const speedLimiter = slowDown({
  windowMs: 15 * 60 * 1000, // 15 minutes
  delayAfter: 50, // allow 50 requests per 15 minutes, then...
  delayMs: 500 // begin adding 500ms of delay per request above 50
});

app.use(limiter);
app.use(speedLimiter);

// Body parser with size limits
app.use(bodyParser.json({ limit: '1mb' }));
app.use(bodyParser.urlencoded({ extended: true, limit: '1mb' }));

// Serve static files with caching
const staticOptions = {
  maxAge: process.env.NODE_ENV === 'production' ? '1d' : 0,
  etag: true,
  lastModified: true,
  setHeaders: (res, path) => {
    if (path.endsWith('.css')) {
      res.setHeader('Cache-Control', 'public, max-age=86400');
    } else if (path.endsWith('.js')) {
      res.setHeader('Cache-Control', 'public, max-age=86400');
    } else if (path.endsWith('.html')) {
      res.setHeader('Cache-Control', 'public, max-age=3600');
    }
  }
};

// Serve optimized files from dist directory if available, otherwise fallback to root
app.use(express.static(path.join(__dirname, 'dist'), staticOptions));
app.use(express.static(__dirname, staticOptions));

// Request timeout middleware
const timeout = (req, res, next) => {
  req.setTimeout(30000, () => {
    res.status(408).json({ success: false, error: 'Request timeout' });
  });
  next();
};

// SMS sending endpoint with optimizations
app.post('/send-sms', timeout, async (req, res) => {
  const { to, message } = req.body;

  // Input validation
  if (!to || !message) {
    return res.status(400).json({ 
      success: false, 
      error: 'Phone number and message are required' 
    });
  }

  // Phone number validation
  const phoneRegex = /^\+?[1-9]\d{1,14}$/;
  if (!phoneRegex.test(to.replace(/\s/g, ''))) {
    return res.status(400).json({ 
      success: false, 
      error: 'Invalid phone number format' 
    });
  }

  // Message length validation
  if (message.length > 160) {
    return res.status(400).json({ 
      success: false, 
      error: 'Message too long (max 160 characters)' 
    });
  }

  try {
    const params = new URLSearchParams();
    params.append('user', 'EsoftInc');       
    params.append('key', '97ad0956acXX');     
    params.append('mobile', to);              
    params.append('message', encodeURIComponent(message)); 
    params.append('senderid', 'TESTBK');      
    params.append('accusage', '3');           
    params.append('unicode', '1');            

    // Add timeout to axios request
    const response = await axios.post('http://login.esoft.asia/submitsms.jsp', params, {
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      timeout: 10000 // 10 second timeout
    });

    if (response.data.includes('success') || response.data.includes('SUCCESS') || response.data.includes('성공')) {
      res.json({ success: true });
    } else {
      res.json({ success: false, error: response.data });
    }
  } catch (error) {
    console.error('SMS sending error:', error.message);
    
    // Handle different types of errors
    if (error.code === 'ECONNABORTED') {
      res.status(408).json({ success: false, error: 'Request timeout' });
    } else if (error.response) {
      res.status(error.response.status).json({ 
        success: false, 
        error: `SMS service error: ${error.response.status}` 
      });
    } else {
      res.status(500).json({ 
        success: false, 
        error: 'Internal server error' 
      });
    }
  }
});

// Health check endpoint
app.get('/health', (req, res) => {
  res.json({ 
    status: 'ok', 
    timestamp: new Date().toISOString(),
    uptime: process.uptime()
  });
});

// Error handling middleware
app.use((err, req, res, next) => {
  console.error('Unhandled error:', err);
  res.status(500).json({ 
    success: false, 
    error: 'Internal server error' 
  });
});

// 404 handler
app.use((req, res) => {
  res.status(404).json({ 
    success: false, 
    error: 'Not found' 
  });
});

app.listen(PORT, () => {
  console.log(`🚀 Optimized SMS server running on port ${PORT}`);
  console.log(`📊 Performance optimizations enabled:`);
  console.log(`   - Compression: ✅`);
  console.log(`   - Security headers: ✅`);
  console.log(`   - Rate limiting: ✅`);
  console.log(`   - Request caching: ✅`);
  console.log(`   - Timeout handling: ✅`);
});
