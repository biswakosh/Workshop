<?php
/**
 * Plugin Name: Workshop Anti-Spam
 * Plugin URI: https://workshop-cms.org/plugins/workshop-antispam/
 * Description: Protects your Workshop site from comment spam using WordPress-compatible comment pre-processing filters.
 * Version: 1.0.0
 * Author: Workshop Security Team
 * Author URI: https://workshop-cms.org
 * License: GPLv2 or later
 * Text Domain: workshop-antispam
 */

add_filter( 'preprocess_comment', 'workshop_antispam_check' );
add_action( 'admin_menu', 'workshop_antispam_menu' );
add_shortcode( 'workshop_protected', 'workshop_antispam_badge' );
add_options_page( 'Workshop Anti-Spam', 'Anti-Spam', 'manage_options', 'workshop-antispam' );
