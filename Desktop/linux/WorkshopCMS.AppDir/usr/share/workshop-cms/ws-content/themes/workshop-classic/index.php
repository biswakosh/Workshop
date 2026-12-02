<?php get_header(); ?>
<main class="wc-main">
  <?php if ( have_posts() ) : while ( have_posts() ) : the_post(); ?>
    <article <?php post_class( 'wc-article' ); ?>>
      <?php the_post_thumbnail(); ?>
      <h2><a href="<?php the_permalink(); ?>"><?php the_title(); ?></a></h2>
      <div class="wc-meta">
        By <?php the_author(); ?> · <?php the_date(); ?> · <?php the_category(); ?>
      </div>
      <div><?php the_excerpt(); ?></div>
      <p><a href="<?php the_permalink(); ?>">Read full article →</a></p>
    </article>
  <?php endwhile; endif; ?>
</main>
<?php get_sidebar(); ?>
<?php get_footer(); ?>
