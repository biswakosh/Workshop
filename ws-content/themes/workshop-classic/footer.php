<footer class="wc-footer">
  <div class="wc-footer-inner">
    <div class="wc-footer-grid">
      <div class="wc-footer-brand">
        <p class="wc-footer-logo"><?php bloginfo( 'name' ); ?></p>
        <p class="wc-footer-copy">Open-source Python web framework with full WordPress API parity, polyglot public_html hosting, and multi-engine SQL studio.</p>
        <div class="wc-footer-standards">
          <a href="/ws-json/ws/v2/" target="_blank">REST API v2</a>
          <span>·</span>
          <a href="/feed/" target="_blank">RSS Feed</a>
          <span>·</span>
          <a href="/sitemap.xml" target="_blank">XML Sitemap</a>
        </div>
      </div>
      <div class="wc-footer-col">
        <h4>Publishing</h4>
        <ul>
          <li><a href="/ws-admin/edit">Posts Manager</a></li>
          <li><a href="/ws-admin/post-new">Write Article</a></li>
          <li><a href="/ws-admin/themes">Theme Switcher</a></li>
          <li><a href="/ws-admin/plugins">PHP Plugins</a></li>
        </ul>
      </div>
      <div class="wc-footer-col">
        <h4>Studio &amp; DB</h4>
        <ul>
          <li><a href="/ws-admin/app-studio">App Studio</a></li>
          <li><a href="/ws-admin/baas-models">BaaS Data Models</a></li>
          <li><a href="/ws-admin/database">6 SQL Engines</a></li>
          <li><a href="/ws-admin/public-html">public_html cPanel</a></li>
        </ul>
      </div>
      <div class="wc-footer-col">
        <h4>Operations</h4>
        <ul>
          <li><a href="/ws-admin/security">WAF Shield</a></li>
          <li><a href="/ws-admin/cron">Scheduled Cron</a></li>
          <li><a href="/ws-admin/site-health">Health Status</a></li>
          <li><a href="/ws-admin/">Admin Control Panel</a></li>
        </ul>
      </div>
    </div>
    <div class="wc-footer-bottom">
      <span>&copy; <?php echo date( 'Y' ); ?> <?php bloginfo( 'name' ); ?> · Workshop Classic Native Theme</span>
      <a href="/ws-admin/">Open Admin Dashboard →</a>
    </div>
  </div>
</footer>
<?php wp_footer(); ?>
</body>
</html>
