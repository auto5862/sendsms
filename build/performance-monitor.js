// Performance Monitoring Script
class PerformanceMonitor {
  constructor() {
    this.metrics = {
      pageLoad: {},
      apiCalls: [],
      errors: [],
      userInteractions: []
    };
    
    this.init();
  }
  
  init() {
    // Monitor page load performance
    this.monitorPageLoad();
    
    // Monitor API calls
    this.monitorAPICalls();
    
    // Monitor errors
    this.monitorErrors();
    
    // Monitor user interactions
    this.monitorUserInteractions();
    
    // Send metrics periodically
    this.startPeriodicReporting();
  }
  
  monitorPageLoad() {
    window.addEventListener('load', () => {
      const navigation = performance.getEntriesByType('navigation')[0];
      const paint = performance.getEntriesByType('paint');
      
      this.metrics.pageLoad = {
        timestamp: Date.now(),
        domContentLoaded: navigation.domContentLoadedEventEnd - navigation.domContentLoadedEventStart,
        loadComplete: navigation.loadEventEnd - navigation.loadEventStart,
        firstPaint: paint.find(p => p.name === 'first-paint')?.startTime || 0,
        firstContentfulPaint: paint.find(p => p.name === 'first-contentful-paint')?.startTime || 0,
        totalLoadTime: navigation.loadEventEnd - navigation.fetchStart
      };
      
      console.log('Page Load Metrics:', this.metrics.pageLoad);
    });
  }
  
  monitorAPICalls() {
    const originalFetch = window.fetch;
    
    window.fetch = async (...args) => {
      const startTime = performance.now();
      const url = args[0];
      
      try {
        const response = await originalFetch(...args);
        const endTime = performance.now();
        
        this.metrics.apiCalls.push({
          url,
          method: args[1]?.method || 'GET',
          duration: endTime - startTime,
          status: response.status,
          timestamp: Date.now()
        });
        
        return response;
      } catch (error) {
        const endTime = performance.now();
        
        this.metrics.apiCalls.push({
          url,
          method: args[1]?.method || 'GET',
          duration: endTime - startTime,
          error: error.message,
          timestamp: Date.now()
        });
        
        throw error;
      }
    };
  }
  
  monitorErrors() {
    window.addEventListener('error', (event) => {
      this.metrics.errors.push({
        message: event.message,
        filename: event.filename,
        lineno: event.lineno,
        colno: event.colno,
        timestamp: Date.now()
      });
    });
    
    window.addEventListener('unhandledrejection', (event) => {
      this.metrics.errors.push({
        type: 'unhandledrejection',
        message: event.reason,
        timestamp: Date.now()
      });
    });
  }
  
  monitorUserInteractions() {
    const form = document.getElementById('smsForm');
    if (form) {
      form.addEventListener('submit', () => {
        this.metrics.userInteractions.push({
          type: 'form_submit',
          timestamp: Date.now()
        });
      });
    }
    
    // Monitor button clicks
    document.addEventListener('click', (event) => {
      if (event.target.tagName === 'BUTTON') {
        this.metrics.userInteractions.push({
          type: 'button_click',
          buttonId: event.target.id,
          timestamp: Date.now()
        });
      }
    });
  }
  
  startPeriodicReporting() {
    setInterval(() => {
      this.reportMetrics();
    }, 60000); // Report every minute
  }
  
  reportMetrics() {
    if (this.metrics.apiCalls.length > 0 || this.metrics.errors.length > 0) {
      // Send metrics to server or analytics service
      fetch('/metrics', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(this.metrics)
      }).catch(error => {
        console.error('Failed to send metrics:', error);
      });
      
      // Clear old metrics
      this.metrics.apiCalls = this.metrics.apiCalls.slice(-50); // Keep last 50
      this.metrics.errors = this.metrics.errors.slice(-20); // Keep last 20
      this.metrics.userInteractions = this.metrics.userInteractions.slice(-100); // Keep last 100
    }
  }
  
  getMetrics() {
    return this.metrics;
  }
  
  // Performance optimization suggestions
  getOptimizationSuggestions() {
    const suggestions = [];
    
    // Check page load time
    if (this.metrics.pageLoad.totalLoadTime > 3000) {
      suggestions.push('Page load time is slow. Consider optimizing images and reducing bundle size.');
    }
    
    // Check API response times
    const avgAPITime = this.metrics.apiCalls.reduce((sum, call) => sum + call.duration, 0) / this.metrics.apiCalls.length;
    if (avgAPITime > 1000) {
      suggestions.push('API calls are slow. Consider implementing caching or optimizing backend.');
    }
    
    // Check error rate
    const errorRate = this.metrics.errors.length / (this.metrics.apiCalls.length + 1);
    if (errorRate > 0.1) {
      suggestions.push('High error rate detected. Review error handling and API stability.');
    }
    
    return suggestions;
  }
}

// Initialize performance monitor
if (typeof window !== 'undefined') {
  window.performanceMonitor = new PerformanceMonitor();
}