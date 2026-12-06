<?php get_header(); ?>

<div class="wc-framework-band">
  <?php the_classic_docs_portal(); ?>
  <?php the_public_html_projects(); ?>
</div>

<div class="wc-container">
  <main class="wc-main">
    <div class="wc-section-header">
      <p class="wc-kicker">Publications &amp; Release Notes</p>
      <h2 class="wc-section-title">From the Workshop Documentation &amp; Journal</h2>
    </div>

    <?php if ( have_posts() ) : while ( have_posts() ) : the_post(); ?>
      <article <?php post_class( 'wc-article' ); ?>>
        <?php the_post_thumbnail(); ?>
        <div class="wc-meta">
          By <?php the_author(); ?> · <?php the_date(); ?> · <?php the_category(); ?>
        </div>
        <h2><a href="<?php the_permalink(); ?>"><?php the_title(); ?></a></h2>
        <div class="wc-excerpt"><?php the_excerpt(); ?></div>
        <p style="margin-bottom:0;"><a href="<?php the_permalink(); ?>" class="wc-read-more">Read full guide →</a></p>
      </article>
    <?php endwhile; endif; ?>
  </main>
  <?php get_sidebar(); ?>
</div>

<?php get_footer(); ?>
