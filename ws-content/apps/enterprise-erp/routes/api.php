<?php

use Illuminate\Support\Facades\Route;

Route::get('/status', function () {
    return response()->json(['app' => 'Enterprise ERP & Inventory', 'engine' => 'Workshop Laravel Bridge', 'status' => 'running']);
});
