// Enhanced e-commerce interactions with animations and error handling
class ShopUI {
  constructor() {
    this.cartPreview = null;
    this.cartTimeout = null;
    this.setupEventListeners();
    this.setupCartPreview();
  }

  setupEventListeners() {
    document.addEventListener('click', this.handleClick.bind(this));
    document.addEventListener('submit', this.handleSubmit.bind(this));
    
    // Quantity inputs
    document.querySelectorAll('.quantity-input').forEach(input => {
      input.addEventListener('change', this.handleQuantityChange.bind(this));
    });
  }

  setupCartPreview() {
    const preview = document.createElement('div');
    preview.className = 'cart-preview';
    preview.innerHTML = `
      <div class="cart-preview-content" style="padding:16px">
        <h3 style="margin:0 0 12px">Cart</h3>
        <div class="cart-preview-items"></div>
      </div>
    `;
    document.body.appendChild(preview);
    this.cartPreview = preview;
  }

  async addToCart(productId, size, color, quantity = 1) {
    try {
      const button = document.querySelector(`[data-add="${productId}"]`);
      if (button) {
        button.classList.add('loading');
        button.disabled = true;
      }

      const response = await fetch('/add_to_cart', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ product_id: productId, size, color, quantity })
      });

      const data = await response.json();
      
      if (data && data.ok) {
        this.updateCartBadge(data.cart_count);
        this.showCartPreview(productId);
        this.showToast('Added to cart', false);
      } else {
        throw new Error(data.message || 'Could not add to cart');
      }
    } catch (error) {
      this.showToast(error.message || 'Could not add to cart', true);
    } finally {
      const button = document.querySelector(`[data-add="${productId}"]`);
      if (button) {
        button.classList.remove('loading');
        button.disabled = false;
      }
    }
  }

  async updateCart(action, index, quantity) {
    try {
      const row = document.querySelector(`[data-cart-row="${index}"]`);
      if (row) row.classList.add('loading');

      const response = await fetch('/update_cart', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action, index, quantity })
      });

      const data = await response.json();
      
      if (data && data.ok) {
        if (action === 'remove') {
          row?.classList.add('slide-out');
          await new Promise(r => setTimeout(r, 300));
        }
        location.reload();
      } else {
        throw new Error('Could not update cart');
      }
    } catch (error) {
      this.showToast(error.message, true);
      if (row) row.classList.remove('loading');
    }
  }

  async showCartPreview(productId) {
    if (this.cartTimeout) {
      clearTimeout(this.cartTimeout);
    }

    try {
      const response = await fetch(`/product/${productId}`);
      const html = await response.text();
      const parser = new DOMParser();
      const doc = parser.parseFromString(html, 'text/html');
      const product = {
        name: doc.querySelector('.product-name')?.textContent,
        price: doc.querySelector('.price')?.textContent,
        image: doc.querySelector('.product-image')?.src
      };

      const preview = document.createElement('div');
      preview.className = 'cart-preview-item';
      preview.innerHTML = `
        <div style="display:flex;gap:12px;align-items:center">
          <img src="${product.image}" style="width:60px;height:60px;object-fit:cover;border-radius:8px">
          <div>
            <div style="font-weight:500">${product.name}</div>
            <div class="price">${product.price}</div>
          </div>
        </div>
      `;

      const items = this.cartPreview.querySelector('.cart-preview-items');
      items.innerHTML = '';
      items.appendChild(preview);
      
      this.cartPreview.classList.add('show');
      this.cartTimeout = setTimeout(() => {
        this.cartPreview.classList.remove('show');
      }, 3000);
    } catch (error) {
      console.error('Failed to show cart preview:', error);
    }
  }

  showToast(message, isError = false) {
    const toast = document.createElement('div');
    toast.className = `toast ${isError ? 'toast-error' : ''}`;
    toast.style.cssText = `
      position: fixed;
      right: 24px;
      bottom: 24px;
      background: ${isError ? 'var(--accent-light)' : 'var(--bg)'};
      color: ${isError ? 'var(--accent-dark)' : '#fff'};
      padding: 16px 24px;
      border-radius: 12px;
      box-shadow: var(--shadow-lg);
      transform: translateY(20px);
      opacity: 0;
      transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
      z-index: 1000;
    `;
    
    toast.textContent = message;
    document.body.appendChild(toast);
    
    requestAnimationFrame(() => {
      toast.style.transform = 'translateY(0)';
      toast.style.opacity = '1';
    });

    setTimeout(() => {
      toast.style.transform = 'translateY(20px)';
      toast.style.opacity = '0';
      setTimeout(() => toast.remove(), 300);
    }, 3000);
  }

  updateCartBadge(count) {
    const badge = document.getElementById('cart-badge');
    if (badge) {
      badge.textContent = count;
      badge.classList.add('pulse');
      setTimeout(() => badge.classList.remove('pulse'), 300);
    }
  }

  handleClick(e) {
    // Add to cart
    if (e.target.matches('[data-add]')) {
      e.preventDefault();
      const pid = e.target.dataset.add;
      let size = e.target.dataset.size || '';
      let color = e.target.dataset.color || '';
      
      const sizeSel = document.getElementById('size-select');
      const colorSel = document.getElementById('color-select');
      if (sizeSel) size = sizeSel.value;
      if (colorSel) color = colorSel.value;
      
      if (!size || !color) {
        this.showToast('Please select size and color');
        window.location.href = `/product/${pid}`;
        return;
      }
      
      this.addToCart(pid, size, color, 1);
    }

    // Cart actions
    if (e.target.matches('[data-action]')) {
      e.preventDefault();
      const action = e.target.dataset.action;
      const index = parseInt(e.target.dataset.index);
      
      if (action === 'remove') {
        this.updateCart('remove', index);
      }
      if (action === 'update') {
        const qty = parseInt(document.querySelector(`[data-qty-${index}]`)?.value || 1);
        this.updateCart('update', index, qty);
      }
    }
  }

  handleSubmit(e) {
    if (e.target.matches('form')) {
      const submitBtn = e.target.querySelector('[type="submit"]');
      if (submitBtn) {
        submitBtn.classList.add('loading');
        submitBtn.disabled = true;
      }
    }
  }

  handleQuantityChange(e) {
    const input = e.target;
    const value = parseInt(input.value) || 1;
    const min = parseInt(input.min) || 1;
    const max = parseInt(input.max) || 99;
    
    input.value = Math.max(min, Math.min(max, value));
    
    if (input.dataset.autoUpdate) {
      const index = input.dataset.qtyIndex;
      if (index !== undefined) {
        this.updateCart('update', parseInt(index), parseInt(input.value));
      }
    }
  }
}

// Initialize shop functionality
const shop = new ShopUI();

// Add some smooth page transitions
document.addEventListener('DOMContentLoaded', () => {
  // Fade in page content
  document.body.style.opacity = '0';
  requestAnimationFrame(() => {
    document.body.style.transition = 'opacity 0.3s ease-out';
    document.body.style.opacity = '1';
  });

  // Smooth scroll for anchor links
  document.querySelectorAll('a[href^="#"]').forEach(anchor => {
    anchor.addEventListener('click', e => {
      e.preventDefault();
      const target = document.querySelector(anchor.getAttribute('href'));
      if (target) {
        target.scrollIntoView({
          behavior: 'smooth',
          block: 'start'
        });
      }
    });
  });
});
