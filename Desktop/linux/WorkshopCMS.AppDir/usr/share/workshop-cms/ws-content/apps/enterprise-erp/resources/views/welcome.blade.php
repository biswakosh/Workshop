@extends('layouts.app')
@section('content')
<div class="card">
  <h1 style="margin-top:0;">Welcome to {{ $appName }}</h1>
  <p>Running inside <strong>Workshop Python Universal Framework Runtime</strong> with full Blade template &amp; Laravel route bridging.</p>
  <p>Workshop CMS Posts Loaded: <strong>{{ $postsCount }}</strong> · Data Collections: <strong>{{ $collectionsCount }}</strong></p>
</div>
<div class="card">
  <h3>Latest Backend Records</h3>
  <ul>
  @foreach($posts as $post)
    <li><strong>{{ $post['post_title'] }}</strong> — <span>{{ $post['post_date'] }}</span></li>
  @endforeach
  </ul>
</div>
@endsection
