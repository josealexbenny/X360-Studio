"""Install only in a disposable stage. The original overlay remains available as a build choice."""
from pathlib import Path
import json,base64,re
HERE=Path(__file__).resolve().parent

def encode_design(path):
    if not path or not path.exists():
        return ''
    def require(ok):
        if not ok:
            raise ValueError('Invalid Studio Touch design. Open Design controls and save a new copy or choose Original overlay.')
    require(path.is_file() and not path.is_symlink() and path.stat().st_size<=65536)
    doc=json.loads(path.read_text())
    require(type(doc)==dict and doc.get('format')=='X360Touch1')
    require(type(doc.get('slots'))==list and len(doc['slots'])==4)
    require(type(doc.get('active'))==int and 0<=doc['active']<4)
    require(doc.get('labels','all') in ('all','custom','off'))
    require(type(doc.get('wheel'))==bool)
    def num(x,a,b):
        require(type(x) in (float,int) and a<=x<=b)
    num(doc.get('sensitivity'),.3,3)
    def string(s):
        require(type(s)==str and len(s)<=16 and all(ord(c)>=32 for c in s))
    for slot in doc['slots']:
        require(type(slot)==dict)
        string(slot.get('name'))
        require(type(slot.get('sprint'))==bool and type(slot.get('enabled'))==bool)
        require(slot.get('target') in ['L3','A','RT','RT+A','RB','LB','B','X','Y'])
        require(type(slot.get('buttons'))==dict)
        require(slot.get('right','swipe') in ('swipe','fixed','floating','off'))
        for k,b in slot['buttons'].items():
            require(k in 'A B X Y LT RT LB RB L3 R3 View Menu ↑ ↓ ← → LS Switch RS Combo'.split() and type(b)==dict)
            string(b.get('name',''))
            string(b.get('icon',''))
            num(b.get('alpha',.81),0,1)
            require(type(b.get('hidden',False))==bool and type(b.get('letter',True))==bool)
            require(b.get('shape','auto') in ('auto','circle','pill','rounded','icon'))
            if 'input' in b:
                require(k not in ('LS','RS','Switch','Combo') and b['input'] in 'A B X Y LT RT LB RB L3 R3 View Menu ↑ ↓ ← →'.split())
            num(b.get('size',1),.55,2)
            if 'x' in b or 'y' in b:
                num(b.get('x'),0,1)
                num(b.get('y'),0,1)
            require(type(b.get('pedal',False))==bool and (not b.get('pedal') or k in ('LT','RT')))
    require(doc['slots'][0]['enabled'])
    # Re-serialize only property-list safe values for NSUserDefaults.
    def valid(x):
        if type(x)==dict:return all(valid(v) for v in x.values())
        if type(x)==list:return all(valid(v) for v in x)
        return type(x) in (int,bool,str,float)
    require(valid(doc))
    data=json.dumps(doc,ensure_ascii=False,allow_nan=False).encode()
    return base64.b64encode(data).decode('ascii')

def render(source,design=None):
    if any(mark not in source for mark in (
        '@implementation GameOverlay {','- (void)dragControl:', 'SDL_UpdateJoysticks();',
        '[_controls addGestureRecognizer:_layoutDrag]', '- (void)setAction:(NSInteger)action pressed:(BOOL)pressed',
        '- (void)moveStick:(int)axis to:(CGPoint)value','__weak GameOverlay* weakOverlay = self;',
        'SDL_GAMEPAD_BUTTON_LEFT_STICK','kLeftTrigger','kRightTrigger','_layoutButton.hidden = physical')):
        return None
    # Editor page stays self-contained, without the preview backdrop.
    page=(HERE/'Touch.html').read_text()
    if ')STUDIOHTML"' in page or page.count('<script>')!=1:
        raise ValueError('Invalid touch editor resource')
    panel=(HERE/'Touch.inc').read_text().replace('__PAGE__',page).replace('__PROFILE__',encode_design(design))
    identity=design.stem if design and re.fullmatch('[0-9a-f]{64}',design.stem) else 'local'
    panel=panel.replace('__IDENTITY__',identity)
    changes=[
      ('@implementation GameOverlay {', panel+'\n@implementation GameOverlay {\n  XTPanel* _studioPad;'),
      ('    _lastCpu = -1.0;', '''    for (UIView *v in _controls.subviews) v.hidden = YES;
    _studioPad = [XTPanel new];
    _studioPad.axis = ^(int axis, CGPoint p){[weakOverlay moveStick:axis to:p];};
    _studioPad.key = ^(NSInteger code, BOOL held){[weakOverlay setAction:code pressed:held];};
    [_controls addSubview:_studioPad];
    _lastCpu = -1.0;'''),
      ('  _controls.frame = self.bounds;', '  _controls.frame = self.bounds;\n  _studioPad.frame = _controls.bounds;'),
      ('  for (UIView* control in _controls.subviews) {\n    NSArray<NSNumber*>* position',
       '  for (UIView* control in _controls.subviews) {\n    if(control==_studioPad)continue;\n    NSArray<NSNumber*>* position'),
      ('  [self setEditingLayout:!_editingLayout];','  [_studioPad editIn:self];'),
      ('- (void)clearControls {','- (void)clearControls {\n  [_studioPad stopInput];'),
      ('- (void)disconnect {','- (void)disconnect {\n  [_studioPad closeEditor];')
    ]
    if '_studioPad' in source or any(source.count(a)!=1 for a,b in changes):
        return None
    for a,b in reversed(changes):
        source=source.replace(a,b)
    return source

def install_slots(host,design=None):
    path=Path(host)/'ios-app/game_overlay.mm'
    cmake=path.with_name('CMakeLists.txt')
    if all(f.is_file() and not f.is_symlink() for f in [path,cmake]):
        result=render(path.read_text(),design)
        build=cmake.read_text()
        ref='"-framework UIKit"'
        if result and ref in build:
            if '"-framework WebKit"' not in build:
                build=build.replace(ref,ref+' "-framework WebKit"')
            path.write_text(result)
            cmake.write_text(build)
            return 'Studio Touch · action labels, fixed/floating/swipe right stick, optional layout switch'
    return 'unavailable for this overlay. Original controls kept.'
