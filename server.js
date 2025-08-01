const express = require('express');
const axios = require('axios');
const bodyParser = require('body-parser');
const compression = require('compression');
const helmet = require('helmet');
const path = require('path');
const app = express();
const PORT = process.env.PORT || 3000;

// Security middleware
app.use(helmet({
  contentSecurityPolicy: {
    directives: {
      defaultSrc: ["'self'"],
      styleSrc: ["'self'", "'unsafe-inline'", "cdn.jsdelivr.net"],
      scriptSrc: ["'self'", "'unsafe-inline'"],
      connectSrc: ["'self'"],
      imgSrc: ["'self'", "data:"],
      fontSrc: ["'self'", "cdn.jsdelivr.net"],
    },
  },
  crossOriginEmbedderPolicy: false
}));

// Compression middleware for better performance
app.use(compression({
  level: 6, // Good balance between compression ratio and speed
  threshold: 1024, // Only compress responses larger than 1KB
  filter: (req, res) => {
    if (req.headers['x-no-compression']) {
      return false;
    }
    return compression.filter(req, res);
  }
}));

// Performance optimizations
app.use(bodyParser.json({ limit: '10mb' }));

// Serve static files with proper caching headers
app.use(express.static(__dirname, {
  maxAge: '1d', // Cache static files for 1 day
  etag: true,
  setHeaders: (res, path) => {
    // Set different cache headers based on file type
    if (path.endsWith('.html')) {
      res.setHeader('Cache-Control', 'public, max-age=300'); // 5 minutes for HTML
    } else if (path.endsWith('.css') || path.endsWith('.js')) {
      res.setHeader('Cache-Control', 'public, max-age=86400'); // 1 day for CSS/JS
    }
  }
}));

// Add security and performance headers
app.use((req, res, next) => {
  res.setHeader('X-Content-Type-Options', 'nosniff');
  res.setHeader('X-Frame-Options', 'DENY');
  res.setHeader('X-XSS-Protection', '1; mode=block');
  
  // Performance headers
  res.setHeader('Connection', 'keep-alive');
  res.setHeader('Keep-Alive', 'timeout=5, max=1000');
  
  next();
});

// Simple rate limiting to prevent abuse
const requestCounts = new Map();
const RATE_LIMIT_WINDOW = 60000; // 1 minute
const MAX_REQUESTS = 10; // Max 10 requests per minute per IP

function rateLimit(req, res, next) {
  const clientIP = req.ip || req.connection.remoteAddress;
  const now = Date.now();
  
  if (!requestCounts.has(clientIP)) {
    requestCounts.set(clientIP, { count: 1, resetTime: now + RATE_LIMIT_WINDOW });
    return next();
  }
  
  const clientData = requestCounts.get(clientIP);
  
  if (now > clientData.resetTime) {
    clientData.count = 1;
    clientData.resetTime = now + RATE_LIMIT_WINDOW;
    return next();
  }
  
  if (clientData.count >= MAX_REQUESTS) {
    return res.status(429).json({ 
      success: false, 
      error: '요청이 너무 많습니다. 잠시 후 다시 시도해주세요.' 
    });
  }
  
  clientData.count++;
  next();
}

// Cleanup rate limiting data periodically
setInterval(() => {
  const now = Date.now();
  for (const [ip, data] of requestCounts.entries()) {
    if (now > data.resetTime) {
      requestCounts.delete(ip);
    }
  }
}, RATE_LIMIT_WINDOW);

// Input validation middleware
function validateSMSInput(req, res, next) {
  const { to, message } = req.body;
  
  if (!to || !message) {
    return res.status(400).json({ 
      success: false, 
      error: '전화번호와 메시지는 필수입니다.' 
    });
  }
  
  // Validate phone number format
  const phoneRegex = /^\+?\d{10,15}$/;
  if (!phoneRegex.test(to.replace(/\s+/g, ''))) {
    return res.status(400).json({ 
      success: false, 
      error: '올바른 전화번호 형식이 아닙니다.' 
    });
  }
  
  // Validate message length
  if (message.length > 1000) {
    return res.status(400).json({ 
      success: false, 
      error: '메시지는 1000자를 초과할 수 없습니다.' 
    });
  }
  
  next();
}

// SMS sending endpoint with optimizations
app.post('/send-sms', rateLimit, validateSMSInput, async (req, res) => {
  const { to, message } = req.body;
  const startTime = Date.now();

  try {
    // Prepare request parameters more efficiently
    const params = new URLSearchParams({
      user: 'EsoftInc',
      key: '97ad0956acXX',
      mobile: to.replace(/\s+/g, ''), // Remove any spaces
      message: encodeURIComponent(message),
      senderid: 'TESTBK',
      accusage: '3',
      unicode: '1'
    });

    // Optimized axios request with timeout and proper error handling
    const response = await axios.post('http://login.esoft.asia/submitsms.jsp', params, {
      headers: { 
        'Content-Type': 'application/x-www-form-urlencoded',
        'User-Agent': 'SMS-Sender/1.0'
      },
      timeout: 15000, // 15 second timeout
      maxRedirects: 3,
      validateStatus: (status) => status < 500 // Accept 4xx as valid responses
    });

    const responseTime = Date.now() - startTime;
    console.log(`SMS API response time: ${responseTime}ms`);

    // More robust success detection
    const responseText = response.data.toString().toLowerCase();
    const isSuccess = responseText.includes('success') || 
                     responseText.includes('성공') || 
                     response.status === 200;

    if (isSuccess) {
      res.json({ 
        success: true,
        responseTime: responseTime
      });
    } else {
      console.warn('SMS send failed:', response.data);
      res.json({ 
        success: false, 
        error: '문자 발송에 실패했습니다. 다시 시도해주세요.'
      });
    }
  } catch (error) {
    const responseTime = Date.now() - startTime;
    console.error('SMS send error:', {
      message: error.message,
      code: error.code,
      responseTime: responseTime
    });

    // Provide user-friendly error messages
    let errorMessage = '문자 발송 중 오류가 발생했습니다.';
    
    if (error.code === 'ECONNABORTED') {
      errorMessage = '요청 시간이 초과되었습니다. 다시 시도해주세요.';
    } else if (error.code === 'ENOTFOUND' || error.code === 'ECONNREFUSED') {
      errorMessage = '서비스에 일시적으로 연결할 수 없습니다.';
    } else if (error.response && error.response.status >= 400) {
      errorMessage = '서버 오류가 발생했습니다.';
    }

    res.status(500).json({ 
      success: false, 
      error: errorMessage
    });
  }
});

// Health check endpoint for monitoring
app.get('/health', (req, res) => {
  res.json({ 
    status: 'healthy', 
    timestamp: new Date().toISOString(),
    uptime: process.uptime(),
    memory: process.memoryUsage()
  });
});

// Handle 404s
app.use('*', (req, res) => {
  res.status(404).json({ error: 'Not found' });
});

// Global error handler
app.use((err, req, res, next) => {
  console.error('Unhandled error:', err);
  res.status(500).json({ 
    success: false, 
    error: '서버 내부 오류가 발생했습니다.' 
  });
});

// Graceful shutdown handling
process.on('SIGTERM', () => {
  console.log('SIGTERM received, shutting down gracefully');
  process.exit(0);
});

process.on('SIGINT', () => {
  console.log('SIGINT received, shutting down gracefully');
  process.exit(0);
});

const server = app.listen(PORT, () => {
  console.log(`🚀 Server running on port ${PORT}`);
  console.log(`📱 SMS Sender ready at http://localhost:${PORT}`);
});

// Optimize server settings
server.keepAliveTimeout = 65000; // Slightly higher than ALB idle timeout
server.headersTimeout = 66000;   // Slightly higher than keepAliveTimeout

module.exports = app;
