<?php get_header(); ?>
<div class="wc-container">
  <main class="wc-main">
    <?php while ( have_posts() ) : the_post(); ?>
      <article <?php post_class( 'wc-article' ); ?>>
        <?php the_post_thumbnail(); ?>
        <h1><?php the_title(); ?></h1>
        <div class="wc-meta">
          By <?php the_author(); ?> · <?php the_date(); ?> · <?php the_category(); ?>
        </div>
        <div class="entry-content"><?php the_content(); ?></div>
        <?php comments_template(); ?>
      </article>
    <?php endwhile; ?>
  </main>
  <?php get_sidebar(); ?>
</div>
<?php get_footer(); ?>
