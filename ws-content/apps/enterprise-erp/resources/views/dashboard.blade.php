@extends('layouts.app')
@section('content')
<div class="card">
  <h1 style="margin-top:0;">{{ $appName }} — Software Control Panel</h1>
  <p>Environment: <code>{{ $appUrl }}</code> · Powered by Workshop Backend API <code>/ws-json/app/v1/</code></p>
</div>
@endsection
