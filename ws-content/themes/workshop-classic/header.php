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
      <a href="<?php echo esc_url( home_url( '/' ) ); ?>" class="wc-brand-mark" aria-hidden="true">W</a>
      <div>
        <p class="wc-site-title"><a href="<?php echo esc_url( home_url( '/' ) ); ?>"><?php bloginfo( 'name' ); ?></a></p>
        <p class="wc-tagline"><?php bloginfo( 'description' ); ?></p>
      </div>
    </div>
    <div class="wc-header-right">
      <nav class="wc-nav" aria-label="Primary Menu">
        <?php wp_nav_menu( array( 'theme_location' => 'primary' ) ); ?>
      </nav>
      <a href="/ws-admin/" class="wc-nav-cta">Admin Panel →</a>
    </div>
  </div>
</header>
