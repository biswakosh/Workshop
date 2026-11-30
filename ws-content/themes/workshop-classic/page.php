<?php get_header(); ?>
<main class="wc-main">
  <?php while ( have_posts() ) : the_post(); ?>
    <article <?php post_class( 'wc-article' ); ?>>
      <h1><?php the_title(); ?></h1>
      <div class="entry-content"><?php the_content(); ?></div>
      <?php comments_template(); ?>
    </article>
  <?php endwhile; ?>
</main>
<?php get_sidebar(); ?>
<?php get_footer(); ?>
