const CACHE_NAME = 'iuc-presence-v4';
const ASSETS = [
    '/',
    '/static/css/style.css',
    '/static/js/htmx.min.js',
    'https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&family=Plus+Jakarta+Sans:wght@300;400;500;600;700&display=swap'
];

// Custom HTML offline page to display if no cache entry is found
const OFFLINE_FALLBACK_HTML = `<!DOCTYPE html>
<html lang="fr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Hors-ligne - IUC Présence</title>
    <style>
        :root {
            --bg-color: #0b0f19;
            --text-primary: #f3f4f6;
            --text-secondary: #9ca3af;
            --primary: #3b82f6;
            --primary-hover: #2563eb;
            --border-color: rgba(255, 255, 255, 0.08);
            --card-bg: rgba(17, 24, 39, 0.7);
        }
        body {
            font-family: 'Outfit', -apple-system, sans-serif;
            background: var(--bg-color);
            color: var(--text-primary);
            display: flex;
            align-items: center;
            justify-content: center;
            height: 100vh;
            margin: 0;
            text-align: center;
        }
        .container {
            max-width: 400px;
            padding: 2.5rem;
            background: var(--card-bg);
            border: 1px solid var(--border-color);
            border-radius: 16px;
            box-shadow: 0 10px 30px rgba(0,0,0,0.5);
            backdrop-filter: blur(8px);
        }
        h1 {
            color: var(--primary);
            margin-top: 0;
            font-size: 1.8rem;
            font-weight: 600;
        }
        p {
            color: var(--text-secondary);
            line-height: 1.5;
            font-size: 0.95rem;
            margin-bottom: 2rem;
        }
        .btn {
            display: inline-block;
            padding: 0.75rem 1.75rem;
            background: var(--primary);
            color: white;
            text-decoration: none;
            border-radius: 8px;
            font-weight: 500;
            transition: background 0.2s ease;
        }
        .btn:hover {
            background: var(--primary-hover);
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>Connexion Perdue</h1>
        <p>Vous êtes actuellement hors-ligne et cette page n'est pas encore enregistrée dans votre cache.</p>
        <a href="javascript:window.location.reload()" class="btn">Réessayer</a>
    </div>
</body>
</html>`;

// Helper to resolve fallback options sequentially when offline
function getOfflineFallback() {
    return caches.match('/login/').then(loginResponse => {
        if (loginResponse) return loginResponse;
        return caches.match('/').then(homeResponse => {
            if (homeResponse) return homeResponse;
            return new Response(OFFLINE_FALLBACK_HTML, {
                status: 200,
                headers: { 'Content-Type': 'text/html; charset=utf-8' }
            });
        });
    });
}

self.addEventListener('install', event => {
    event.waitUntil(
        caches.open(CACHE_NAME).then(cache => {
            // Fetch assets in parallel and cache them individually.
            // This prevents redirect responses or single failures from breaking the whole install.
            const cachePromises = ASSETS.map(asset => {
                return fetch(asset)
                    .then(response => {
                        if (response.ok) {
                            return cache.put(asset, response);
                        }
                        console.warn(`Asset non enregistré (Status ${response.status}): ${asset}`);
                    })
                    .catch(err => {
                        console.error(`Échec de récupération de l'asset pendant l'install: ${asset}`, err);
                    });
            });
            return Promise.all(cachePromises);
        })
    );
    self.skipWaiting();
});

self.addEventListener('activate', event => {
    event.waitUntil(
        caches.keys().then(keys => {
            return Promise.all(
                keys.filter(key => key !== CACHE_NAME).map(key => caches.delete(key))
            );
        })
    );
    self.clients.claim();
});

self.addEventListener('fetch', event => {
    // Only cache GET requests and ignore chrome-extension / external requests
    if (event.request.method !== 'GET' || !event.request.url.startsWith(self.location.origin)) return;

    const url = new URL(event.request.url);
    
    // ---------------------------------------------------------------
    // NETWORK-ONLY (never cache) for pages that contain CSRF tokens.
    // Caching these pages causes 403 errors because the cached HTML
    // has a stale CSRF token that doesn't match the server cookie.
    // ---------------------------------------------------------------
    const neverCachePaths = ['/login/', '/logout/'];
    if (neverCachePaths.some(path => url.pathname === path)) {
        event.respondWith(fetch(event.request));
        return;
    }

    // Network-First strategy for dynamic/admin pages
    if (url.pathname.includes('/admin/') || url.pathname.includes('/seance/') ||
        url.pathname.includes('/dashboard/') || url.pathname.includes('/admin-iuc/')) {
        event.respondWith(
            fetch(event.request)
                .then(networkResponse => {
                    if (networkResponse.status === 200) {
                        const clonedResponse = networkResponse.clone();
                        caches.open(CACHE_NAME).then(cache => cache.put(event.request, clonedResponse));
                    }
                    return networkResponse;
                })
                .catch(() => {
                    return caches.match(event.request).then(cachedResponse => {
                        return cachedResponse || getOfflineFallback();
                    });
                })
        );
        return;
    }

    // Stale-While-Revalidate strategy for static resources and home page
    event.respondWith(
        caches.match(event.request).then(cachedResponse => {
            if (cachedResponse) {
                // Fetch in background to update cache
                fetch(event.request).then(networkResponse => {
                    if (networkResponse.status === 200) {
                        caches.open(CACHE_NAME).then(cache => cache.put(event.request, networkResponse));
                    }
                }).catch(() => {/* Ignore network errors offline */});
                return cachedResponse;
            }
            
            return fetch(event.request).then(networkResponse => {
                if (networkResponse.status === 200) {
                    const clonedResponse = networkResponse.clone();
                    caches.open(CACHE_NAME).then(cache => cache.put(event.request, clonedResponse));
                }
                return networkResponse;
            }).catch(() => {
                return getOfflineFallback();
            });
        })
    );
});
