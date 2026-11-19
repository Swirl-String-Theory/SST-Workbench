"""GUI launcher: Vulkan (original-like Taichi GGUI) and desktop fallback.

Launch with: python -m free_euler.gui [--renderer auto|vulkan|desktop] [--xyz FILE ...]
"""
import argparse
import importlib.util

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--renderer',choices=['auto','vulkan','desktop'],default='auto')
    p.add_argument('--xyz',nargs='+',default=[])
    a=p.parse_args(argv)
    renderer=a.renderer
    if renderer=='auto':renderer='vulkan' if importlib.util.find_spec('taichi') else 'desktop'
    if renderer=='vulkan':
        from .gui_vulkan import main as launch
        try:launch(a.xyz)
        except Exception as exc:
            if a.renderer!='auto':raise
            print('Taichi Vulkan unavailable:',exc,'\nFalling back to Tkinter/Matplotlib desktop GUI.')
            from .gui_desktop import main as desktop
            desktop()
    else:
        from .gui_desktop import main as launch
        launch()

if __name__=='__main__':main()
