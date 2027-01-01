/* Local notifications only. No cache, push provider, network polling or secrets. */
self.addEventListener('notificationclick', event => {
  event.notification.close();
  event.waitUntil((async () => {
    const windows = await self.clients.matchAll({type: 'window', includeUncontrolled: true});
    for (const client of windows) {
      if (new URL(client.url).origin === self.location.origin) {
        await client.focus(); return;
      }
    }
    await self.clients.openWindow('/');
  })());
});
