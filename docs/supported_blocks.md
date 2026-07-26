# Supported Blocks

This is an exhaustive list of all supported and unsupported blocks.
If a block is missing from this list, or if a block has an incorrect
behavior which is not documented here, please open an issue.

Extensions which are not yet supported are not on this list.

Thanks to [scratchblocks](https://scratchblocks.github.io/) for generating these images.

## Motion

All motion blocks are fully supported.

![motion blocks list](scratchblocks/svg/motion.svg)

## Looks

### Speech bubbles

Looks speech and thought bubble blocks are not yet supported. They are reported during conversion and currently have no runtime effect.

![looks speech blocks](scratchblocks/svg/looks_speech.svg)

### Graphic effects

All standard graphic effect blocks are implemented. Color, brightness, and
ghost closely follow Scratch behavior; pixelate, mosaic, fisheye, and whirl
use Pygame approximations and can render differently. Clearing graphic effects
is supported.

![looks effect blocks](scratchblocks/svg/looks_effects.svg)

### Other looks

All other looks blocks are fully supported

![looks block list](scratchblocks/svg/looks.svg)

## Events

## When greater than

The when greater than block is not fully implemented. Timer events are supported, but microphone input is not, so loudness events do not work.

![when greater than events](scratchblocks/svg/events_greater.svg)

## Other events

All other event blocks are supported. Note that there are some edge cases where events will run in a different order than expected. Most projects will run correctly, but some which rely on Scratch to order events in a very specific way may have issues.

![event blocks list](scratchblocks/svg/events.svg)

## Control

All control blocks are fully supported.

![control blocks list](scratchblocks/svg/control.svg)

## Sensing

### Touching color

Touching-color and color-touching-color sensing are implemented. They inspect
rendered sprite, backdrop, and pen pixels; color comparisons and performance
may differ from Scratch in complex scenes.

![sensing color blocks](scratchblocks/svg/sensing_color.svg)

### Ask blocks

The sensing ask blocks do not yet fully work. Using them will show
a prompt in the console window, which will hang the program.

![sensing ask blocks](scratchblocks/svg/sensing_ask.svg)

### Drag blocks

Sprite dragging not implemented, so the set drag mode block does not work.

![sensing set drag block](scratchblocks/svg/sensing_drag.svg)

### Sensing loudness

The microphone does not work, so the loudness sensing block does
not report loudness.

![sensing loudness reporter](scratchblocks/svg/sensing_loudness.svg)

### Other sensing

All other sensing blocks are fully implemented.

![sensing block list](scratchblocks/svg/sensing.svg)

## Operators

All operator blocks are fully implemented.

![operator block list](scratchblocks/svg/operators.svg)

## Variables

### Variable monitors

Variable and list monitors are supported, including normal, large, slider,
and scrollable list displays. The show and hide blocks update the matching
monitor at runtime. Built-in x position, y position, direction, and timer
monitors are also supported; other reporter monitor types are skipped with a
warning.

![variable show/hide blocks](scratchblocks/svg/variable_monitors.svg)

### Other variables

All other variable and list blocks are fully implemented.

![variable and list blocks](scratchblocks/svg/variables.svg)

## Custom blocks

Custom blocks with arguments and with "run without screen refresh"
are fully implemented.

![custom blocks](scratchblocks/svg/custom.svg)

## Pen

All pen blocks are fully implemented. Note that the pen does not always
draw exactly as expected, so there may be a few differences. A few
glitches with the pen clipping on the screen have also been observed.

![pen blocks](scratchblocks/svg/pen.svg)

## Hidden blocks

Some hidden blocks are supported and act as expected. Notably, the `all at once` block
functions and runs its contents without screen refresh.

![hidden blocks](scratchblocks/svg/hidden.svg)
