<!DOCTYPE html>
<html <?php language_attributes(); ?>>
<head>
  <meta charset="<?php bloginfo( 'charset' ); ?>" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title><?php wp_title(); ?></title>
  <?php wp_head(); ?>
</head>
<body <?php body_class(); ?>>
<header class="wc-header">
  <div class="wc-header-inner">
    <div class="wc-brand-wrap">
      <a href="<?php echo esc_url( home_url( '/' ) ); ?>" class="wc-logo-link" aria-label="<?php bloginfo( 'name' ); ?>">
        <img src="/ws-admin/images/workshop-logo.png" alt="<?php bloginfo( 'name' ); ?>" />
      </a>
      <p class="wc-site-title"><a href="<?php echo esc_url( home_url( '/' ) ); ?>"><?php bloginfo( 'name' ); ?></a></p>
    </div>

    <nav class="wc-nav" id="wcPrimaryNav" aria-label="Primary Documentation Menu">
      <ul class="menu">
        <li><a href="/#wc-overview">Overview</a></li>
        <li><a href="/#docs-workflow">How It Works</a></li>
        <li><a href="/#docs-options">Options Guide</a></li>
        <li><a href="/#docs-files">Docs &amp; API</a></li>
      </ul>
    </nav>

    <div class="wc-header-right">
      <a href="/ws-admin/" class="wc-nav-cta">Admin Console →</a>
      <button type="button" class="wc-mobile-toggle" id="wcMobileToggle" aria-expanded="false" aria-controls="wcPrimaryNav">Menu</button>
    </div>
  </div>
</header>
<script>
  (function() {
    var toggle = document.getElementById('wcMobileToggle');
    var nav = document.getElementById('wcPrimaryNav');
    if (!toggle || !nav) return;
    toggle.addEventListener('click', function() {
      var opened = nav.classList.toggle('is-open');
      toggle.setAttribute('aria-expanded', opened ? 'true' : 'false');
    });
    nav.querySelectorAll('a').forEach(function(link) {
      link.addEventListener('click', function() {
        if (nav.classList.contains('is-open')) {
          nav.classList.remove('is-open');
          toggle.setAttribute('aria-expanded', 'false');
        }
      });
    });
  })();
</script>
