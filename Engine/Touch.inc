// Touch pad for the existing virtual SDL gamepad. UIKit owns live touches.
// WebKit is created on demand for editing only, then released.
#import <WebKit/WebKit.h>
#import <UniformTypeIdentifiers/UniformTypeIdentifiers.h>

static NSString *const XTPreferences = @"X360Touch1";
static NSString *const XTStore = @"X360TouchPreview.__IDENTITY__";
static const char *XTDocument = R"STUDIOHTML(__PAGE__)STUDIOHTML";
static NSArray<NSString*> *XTKeys() {
  return @[@"A",@"B",@"X",@"Y",@"LB",@"RB",@"LT",@"RT",@"L3",@"R3",
           @"↑",@"↓",@"←",@"→",@"View",@"Menu",@"LS",@"Switch",@"RS",@"Combo"];
}
static NSDictionary *XTDefaults() {
  NSString *profile=@"__PROFILE__";
  if(profile.length){
    NSData *json=[[NSData alloc] initWithBase64EncodedString:profile options:0];
    NSDictionary *custom=json?[NSJSONSerialization JSONObjectWithData:json options:0 error:nil]:nil;
    if([custom[@"format"] isEqual:XTPreferences])return custom;
  }
  NSMutableArray *slots=[NSMutableArray array];
  for(NSString *n in @[@"On foot",@"Car",@"Bike",@"Combat"])
    [slots addObject:@{@"name":n,@"buttons":@{},@"sprint":@NO,@"target":@"L3",@"enabled":@YES,@"right":@"swipe"}];
  return @{@"format":XTPreferences,@"slots":slots,@"active":@0,@"wheel":@NO,@"sensitivity":@1};
}
static CGFloat XTLimit(CGFloat x,CGFloat a,CGFloat b){return MAX(a,MIN(b,x));}
static NSString *XTEncode(id object) {
  return [[NSJSONSerialization dataWithJSONObject:object options:0 error:nil] base64EncodedStringWithOptions:0];
}
static NSString *XTDecode(NSString *base64) {
  return [NSString stringWithFormat:@"JSON.parse(new TextDecoder().decode(Uint8Array.from(atob('%@'),c=>c.charCodeAt(0))))",base64];
}
static void XTLabel(NSString *label, CGRect area, CGFloat font, UIColor *color) {
  if(!label.length)return;
  UIFont *face=[UIFont systemFontOfSize:font weight:UIFontWeightSemibold];
  CGFloat scale=MIN(1.,area.size.width/MAX(1.,[label sizeWithAttributes:@{NSFontAttributeName:face}].width));
  face=[face fontWithSize:MAX(4.,scale*font)];
  NSDictionary *attrs=@{NSFontAttributeName:face,NSForegroundColorAttributeName:color};
  CGSize s=[label sizeWithAttributes:attrs];
  [label drawAtPoint:CGPointMake(CGRectGetMidX(area)-s.width/2,CGRectGetMidY(area)-s.height/2) withAttributes:attrs];
}
// These two symbols share their 24-point geometry with the editor.
static void XTActionGlyph(CGContextRef ctx,BOOL fire,CGFloat x,CGFloat y,CGFloat size,UIColor *color) {
  CGContextSaveGState(ctx);
  CGContextTranslateCTM(ctx,x-size/2,y-size/2);
  CGContextScaleCTM(ctx,size/24,size/24);
  CGContextSetLineWidth(ctx,1.9);
  CGContextSetLineCap(ctx,kCGLineCapRound);
  CGContextSetLineJoin(ctx,kCGLineJoinRound);
  [color setStroke];
  CGContextBeginPath(ctx);
  if(fire){
    CGContextMoveToPoint(ctx,3,18); CGContextAddLineToPoint(ctx,6,21);
    CGContextAddLineToPoint(ctx,17,10); CGContextAddLineToPoint(ctx,14,7); CGContextClosePath(ctx);
    CGContextMoveToPoint(ctx,12,9); CGContextAddLineToPoint(ctx,15,12);
    CGContextMoveToPoint(ctx,14,7); CGContextAddQuadCurveToPoint(ctx,17,3,21,3);
    CGContextAddQuadCurveToPoint(ctx,21,7,17,10);
    CGContextMoveToPoint(ctx,2,13); CGContextAddLineToPoint(ctx,7,8);
    CGContextMoveToPoint(ctx,11,22); CGContextAddLineToPoint(ctx,16,17);
  }else{
    CGContextAddEllipseInRect(ctx,CGRectMake(5,5,14,14));
    CGContextMoveToPoint(ctx,4,5); CGContextAddQuadCurveToPoint(ctx,-1,12,4,19);
    CGContextMoveToPoint(ctx,20,5); CGContextAddQuadCurveToPoint(ctx,25,12,20,19);
    CGContextMoveToPoint(ctx,10,16); CGContextAddLineToPoint(ctx,10,8); CGContextAddLineToPoint(ctx,13,8);
    CGContextAddCurveToPoint(ctx,16,8,16,12.5,13,12.5); CGContextAddLineToPoint(ctx,10,12.5);
  }
  CGContextStrokePath(ctx);
  CGContextRestoreGState(ctx);
}
@interface XTPanel : UIView <WKScriptMessageHandler, UIDocumentPickerDelegate, WKNavigationDelegate>
@property(nonatomic,copy) void (^axis)(int,CGPoint);
@property(nonatomic,copy) void (^key)(NSInteger,BOOL);
- (void)stopInput;
- (void)updateRight:(CGPoint)p;
- (void)editIn:(UIView*)overlay;
- (void)closeEditor;
@end

@implementation XTPanel {
  NSMutableDictionary *_cfg;
  NSDictionary *_spec;
  NSArray<NSString*> *_keys;
  NSArray<NSNumber*> *_codes;
  NSMutableDictionary<NSString*,NSValue*> *_rects;
  NSMutableDictionary<NSString*,UITouch*> *_held;
  NSMutableSet<NSString*> *_pressed;
  UITouch *_left,*_look,*_dial;
  CGPoint _center,_motion,_lastPoint,_start,_rightCenter,_rightMotion;
  NSInteger _choice;
  BOOL _sprint;
  CGFloat _d;
  NSTimer *_zero;
  WKWebView *_editor;
  UIButton *_exitEditor;
  BOOL _editorReady;
  NSURL *_exportURL;
}
- (instancetype)init {
  if((self=[super initWithFrame:CGRectZero])){
    self.backgroundColor=UIColor.clearColor; self.multipleTouchEnabled=YES;self.opaque=NO;
    _keys=XTKeys();
    _codes=@[@(SDL_GAMEPAD_BUTTON_SOUTH),@(SDL_GAMEPAD_BUTTON_EAST),@(SDL_GAMEPAD_BUTTON_WEST),@(SDL_GAMEPAD_BUTTON_NORTH),
      @(SDL_GAMEPAD_BUTTON_LEFT_SHOULDER),@(SDL_GAMEPAD_BUTTON_RIGHT_SHOULDER),@(kLeftTrigger),@(kRightTrigger),
      @(SDL_GAMEPAD_BUTTON_LEFT_STICK),@(SDL_GAMEPAD_BUTTON_RIGHT_STICK),@(SDL_GAMEPAD_BUTTON_DPAD_UP),
      @(SDL_GAMEPAD_BUTTON_DPAD_DOWN),@(SDL_GAMEPAD_BUTTON_DPAD_LEFT),@(SDL_GAMEPAD_BUTTON_DPAD_RIGHT),
      @(SDL_GAMEPAD_BUTTON_BACK),@(SDL_GAMEPAD_BUTTON_START)];
    _rects=[NSMutableDictionary dictionary];_held=[NSMutableDictionary dictionary];_pressed=[NSMutableSet set];
    NSDictionary *loaded=[NSUserDefaults.standardUserDefaults dictionaryForKey:XTStore];
    _cfg=[([loaded[@"format"] isEqual:XTPreferences] && [loaded[@"slots"] count]==4 ? loaded : XTDefaults()) mutableCopy];
    _choice=-1;
    [self selectIndex:[_cfg[@"active"] integerValue]];
  }
  return self;
}
- (void)selectIndex:(NSInteger)i {
  [self stopInput];
  if(i<0||i>3||![_cfg[@"wheel"] boolValue]||![_cfg[@"slots"][i][@"enabled"] boolValue])i=0;
  _cfg[@"active"]=@(i);_spec=_cfg[@"slots"][i];
  [NSUserDefaults.standardUserDefaults setObject:_cfg forKey:XTStore];
  [self setNeedsLayout];[self setNeedsDisplay];
}
- (NSDictionary*)styleFor:(NSString*)key {
  NSDictionary *custom=_spec[@"buttons"][key];
  if(custom)return custom;
  if([_spec[@"name"] isEqual:@"Car"]&&([key isEqual:@"LT"]||[key isEqual:@"RT"]))
    return @{@"name":([key isEqual:@"LT"]?@"Brake":@"Gas"),@"pedal":@YES};
  return @{};
}
- (NSString*)rightMode {
  NSString *v=_spec[@"right"];
  return [@[@"fixed",@"floating",@"off"] containsObject:v?:@""]?v:@"swipe";
}
- (void)layoutSubviews {
  [super layoutSubviews];
  CGRect a=UIEdgeInsetsInsetRect(self.bounds,self.safeAreaInsets);
  CGFloat W=a.size.width,H=a.size.height,hh=H-56;
  if(hh<=0||W<=0)return;
  CGFloat d=MIN(MIN(XTLimit(H*.09,44,78),hh*.137),W*.067);
  _d=d;
  CGFloat r=MAX(d*1.07,MIN(.145*W,2.1*d)),y=MIN(.51*hh,hh-4.2*d),g=1.13*d,c=W-r;
  CGPoint pts[]={{c,y+g},{c+g,y},{c-g,y},{c,y-g},{r+2.32*d,y+.58*d},{c-2.32*d,y+.58*d},
     {r+2.32*d,y-.58*d},{c-2.32*d,y-.58*d},{r+1.91*d,hh-.78*d},{c-1.91*d,hh-.78*d},
     {r,y-g},{r,y+g},{r-g,y},{r+g,y},{W/2-.77*d,hh-.78*d},{W/2+.77*d,hh-.78*d},{r,hh-1.31*d},{r+3.51*d,hh-2.36*d},{c-1.55*d,hh-1.18*d},{W/2,hh-1.58*d}};
  [_rects removeAllObjects];
  CGFloat margin=5*H/800;
  for(NSUInteger i=0;i<_keys.count;i++){
    if(i==17&&![_cfg[@"wheel"] boolValue])continue;
    NSString *k=_keys[i];NSDictionary *b=[self styleFor:k];
    if([b[@"hidden"] boolValue] && i!=16 && i!=18)continue;
    if(i==18&&!([[self rightMode] isEqual:@"fixed"]||[[self rightMode] isEqual:@"floating"]))continue;
    if(i==19&&!_spec[@"buttons"][k])continue;
    CGFloat z=d*(b[@"size"]?[b[@"size"] doubleValue]:1);
    if(i==16)z*=2.2; if(i==18)z*=1.55;
    if(i==8||i==9||i==17)z*=.86;
    NSString *shape=b[@"shape"]?:@"auto";
    BOOL pedal=[b[@"pedal"] boolValue]&&[shape isEqual:@"auto"],wide=i==14||i==15||i==19;
    BOOL pill=[shape isEqual:@"pill"],automatic=[shape isEqual:@"auto"];
    if(pedal && [_spec[@"name"] isEqual:@"Car"] && (i==6||i==7))pts[i]=CGPointMake(c+(i==6?-.54:.94)*d,hh-1.26*d);
    CGFloat w=z*(pedal?1.08:pill?1.60:(automatic&&wide)?1.36:1),h=z*(pedal?1.85:(pill||(automatic&&wide))?.72:1);
    CGFloat x=b[@"x"]?[b[@"x"] doubleValue]*W:pts[i].x,cy=b[@"y"]?[b[@"y"] doubleValue]*hh:pts[i].y;
    x=XTLimit(x,w*.5+margin,(i==16?W*.5:W)-w*.5-margin);cy=XTLimit(cy,h*.5+margin,hh-h*.5-margin);
    _rects[k]=[NSValue valueWithCGRect:CGRectMake(a.origin.x+x-w/2,a.origin.y+56+cy-h/2,w,h)];
  }
  [self setNeedsDisplay];
}
- (void)drawRect:(CGRect)unused {
  CGContextRef ctx=UIGraphicsGetCurrentContext();
  UIColor *gold=[UIColor colorWithRed:.94 green:.90 blue:.76 alpha:1];
  UIColor *lime=[UIColor colorWithRed:.51 green:.97 blue:.85 alpha:1], *white=UIColor.whiteColor;
  UIColor *ink=[UIColor colorWithRed:.035 green:.072 blue:.11 alpha:1];
  static NSDictionary *icons=@{@"aim":@"scope",@"bolt":@"bolt",@"shield":@"shield.lefthalf.filled",
   @"jump":@"arrow.up.to.line",@"use":@"rectangle.portrait.and.arrow.right",@"blade":@"pencil.tip",
   @"reload":@"arrow.clockwise",@"star":@"star",@"car":@"car",@"pedal":@"rectangle.portrait.split.3x1",
   @"cross":@"cross",@"hand":@"hand.raised",@"flame":@"flame",@"map":@"map",@"pause":@"pause",@"wheel":@"square.grid.2x2"};
  for(NSString *k in _keys){
    if(!_rects[k])continue;
    CGRect f=_rects[k].CGRectValue;CGFloat w=f.size.width,h=f.size.height;
    NSDictionary *b=[self styleFor:k];BOOL held=_held[k]!=nil||[_pressed containsObject:k],ls=[k isEqual:@"LS"],rs=[k isEqual:@"RS"],dial=[k isEqual:@"Switch"];
    if(dial&&_dial)continue;
    if(ls&&_left)f.origin=CGPointMake(_center.x-w/2,_center.y-h/2); if(rs&&_look)f.origin=CGPointMake(_rightCenter.x-w/2,_rightCenter.y-h/2);
    CGFloat x=CGRectGetMidX(f),y=CGRectGetMidY(f);
    if(!CGRectIntersectsRect(f,unused))continue;
    CGContextSaveGState(ctx);
    CGContextSetAlpha(ctx,b[@"alpha"]?[b[@"alpha"] doubleValue]:.81);
    CGContextBeginTransparencyLayerWithRect(ctx,f,NULL);
    NSString *shape=b[@"shape"]?:@"auto";
    CGFloat radius=[shape isEqual:@"rounded"]?MIN(w,h)*.25:([shape isEqual:@"auto"]&&[b[@"pedal"] boolValue])?w*.2:MIN(w,h)/2;
    UIBezierPath *edge=[UIBezierPath bezierPathWithRoundedRect:CGRectInset(f,1,1) cornerRadius:radius];
    NSString *ic=[b[@"icon"] length]?b[@"icon"]:(dial?@"wheel":[b[@"pedal"] boolValue]?@"pedal":@"");
    BOOL custom=![_cfg[@"labels"] isEqual:@"off"] && [b[@"name"] length]>0;
    BOOL letter=(! _cfg[@"labels"]||[_cfg[@"labels"] isEqual:@"all"])&&(!b[@"letter"]||[b[@"letter"] boolValue]);
    NSString *input=b[@"input"]?:([k isEqual:@"Combo"]?@"LB+RB":k);
    NSString *title=custom?b[@"name"]:(letter?(dial?_spec[@"name"]:input):@"");
    if(![shape isEqual:@"icon"]||ls||rs||(!title.length&&!ic.length)){
      [(held?lime:[ink colorWithAlphaComponent:.34]) setFill];[edge fill];
      [[(dial?gold:white) colorWithAlphaComponent:.82] setStroke];edge.lineWidth=1.25;[edge stroke];
    }
    UIColor *fg=held?ink:white;

    if(ls||rs){
      CGPoint motion=ls?_motion:_rightMotion;
      UIBezierPath *knob=[UIBezierPath bezierPathWithOvalInRect:CGRectMake(x+w*.32*motion.x-w*.175,y+w*.32*motion.y-w*.175,w*.35,w*.35)];
      [(ls&&_sprint?lime:[white colorWithAlphaComponent:.55]) setFill];[knob fill];[knob stroke];
      if(custom)XTLabel(b[@"name"],CGRectMake(x-w*.37,y+h*.21,w*.74,h*.24),15,white);
    }else{
      BOOL secondary=custom&&letter&&!dial;
      CGFloat base=MIN(w,h);
      if(ic.length){
        CGFloat sz=base*(title.length?.35:.59),cy=y-(title.length?h*(secondary?.22:.155):0);
        if([ic isEqual:@"fire"]||[ic isEqual:@"handbrake"]){
          XTActionGlyph(ctx,[ic isEqual:@"fire"],x,cy,sz,fg);
        }else{
          UIImage *img=[UIImage systemImageNamed:icons[ic]?:@"circle"]?:[UIImage systemImageNamed:@"rectangle.portrait"];
          if(img){
            CGFloat scale=sz/MAX(img.size.width,img.size.height),iw=img.size.width*scale,ih=img.size.height*scale;
            [[img imageWithTintColor:fg renderingMode:UIImageRenderingModeAlwaysOriginal] drawInRect:CGRectMake(x-iw/2,cy-ih/2,iw,ih)];
          }
        }
      }
      CGFloat ty=y+h*(ic.length?(secondary?.077:.205):(secondary?-.113:0));
      CGFloat font=base*(ic.length?.224:custom?.265:.35);
      XTLabel(title,CGRectMake(x-w*.42,ty-h*.2,w*.84,h*.4),font,fg);
      if(secondary)XTLabel(input,CGRectMake(x-.35*w,y+h*(ic.length?.20:.053),w*.7,h*.2),base*.16,fg);
    }
    CGContextEndTransparencyLayer(ctx);CGContextRestoreGState(ctx);
  }
  if(_dial){
    CGFloat r=_d*.45,margin=_d+r+2;
    CGRect safe=UIEdgeInsetsInsetRect(self.bounds,self.safeAreaInsets);
    CGRect origin=_rects[@"Switch"].CGRectValue;
    CGFloat x=XTLimit(CGRectGetMidX(origin),safe.origin.x+margin,safe.origin.x+safe.size.width-margin);
    CGFloat y=XTLimit(CGRectGetMidY(origin),safe.origin.y+margin,safe.origin.y+safe.size.height-margin);
    NSDictionary *symbols=@{@"On foot":@"figure.walk",@"Foot":@"figure.walk",@"Car":@"car",@"Bike":@"bicycle",@"Boat":@"sailboat",@"Combat":@"shield"};
    NSArray *arrows=@[@"arrow.up",@"arrow.down",@"arrow.left",@"arrow.right"];
    for(int i=0;i<=4;i++){
      BOOL hub=i==4,on=!hub&&i==_choice;
      NSDictionary *s=hub?nil:_cfg[@"slots"][i];if(!hub&&![s[@"enabled"] boolValue])continue;
      CGFloat px=x+(i==2?-_d:i==3?_d:0),py=y+(i==0?-_d:i==1?_d:0),rad=hub?_d*.27:r;
      UIBezierPath *outline=[UIBezierPath bezierPathWithOvalInRect:CGRectMake(px-rad,py-rad,rad*2,rad*2)];
      [(on?gold:[ink colorWithAlphaComponent:.88]) setFill];[outline fill];
      [(on||i==[_cfg[@"active"] integerValue]?gold:[white colorWithAlphaComponent:.78]) setStroke];
      outline.lineWidth=on?1.8:1.15;[outline stroke];
      UIColor *fg=on?ink:white;
      NSString *symbol=hub?@"xmark":(symbols[s[@"name"]]?:arrows[i]);
      UIImage *image=[UIImage systemImageNamed:symbol];
      if(image){
        CGFloat scale=(hub?rad*.78:r*.62)/MAX(1.,MAX(image.size.width,image.size.height));
        CGFloat w=image.size.width*scale,h=image.size.height*scale;
        [[image imageWithTintColor:fg renderingMode:UIImageRenderingModeAlwaysOriginal] drawInRect:CGRectMake(px-w/2,py-(hub?0:r*.32)-h/2,w,h)];
      }
      if(!hub)XTLabel(s[@"name"],CGRectMake(px-.82*r,py+.10*r,1.64*r,.56*r),r*.40,fg);
    }
  }
}
- (void)syncKeys {
  NSMutableSet *next=[NSMutableSet set];
  NSArray *inputs=[_keys subarrayWithRange:NSMakeRange(0,_codes.count)];
  for(NSString *k in _held){
    if([k isEqual:@"Combo"]){[next addObjectsFromArray:@[@"LB",@"RB"]];continue;}
    NSString *mapped=[self styleFor:k][@"input"];
    [next addObject:[inputs containsObject:mapped?:@""]?mapped:k];
  }
  if(_sprint)[next addObjectsFromArray:[_spec[@"target"] componentsSeparatedByString:@"+"]];
  for(NSUInteger i=0;i<_codes.count;i++){
    NSString *k=_keys[i]; BOOL b=[next containsObject:k];
    if(self.key&&b!=[_pressed containsObject:k])self.key(_codes[i].integerValue,b);
  }
  BOOL changed=![_pressed isEqualToSet:next];
  _pressed=next;if(changed)[self setNeedsDisplay];
}
- (void)zeroLook {
  [_zero invalidate];_zero=nil;
  if(self.axis)self.axis(SDL_GAMEPAD_AXIS_RIGHTX,CGPointZero);
}
- (void)stopInput {
  _left=_look=_dial=nil;_motion=_rightMotion=CGPointZero;_sprint=NO;_choice=-1;[_held removeAllObjects];
  [self syncKeys];[self setNeedsDisplay];[self zeroLook];if(self.axis)self.axis(SDL_GAMEPAD_AXIS_LEFTX,CGPointZero);
}
- (void)touchesBegan:(NSSet<UITouch*>*)touches withEvent:(UIEvent*)event {
  [self layoutIfNeeded];
  for(UITouch *t in touches){
    CGPoint p=[t locationInView:self];NSString *hit=nil;
    for(NSString *k in _keys.reverseObjectEnumerator){
      if([k isEqual:@"LS"]||!_rects[k])continue;
      CGRect f=_rects[k].CGRectValue;
      if(!CGRectContainsPoint(f,p))continue;
      if(![[self styleFor:k][@"shape"] isEqual:@"rounded"]&&fabs(f.size.width-f.size.height)<.1 && hypot(p.x-CGRectGetMidX(f),p.y-CGRectGetMidY(f))>f.size.width/2)continue;
      hit=k;break;
    }
    if([hit isEqual:@"Switch"]){if(!_dial){_dial=t;_start=p;_choice=-1;[self setNeedsDisplay];}}
    else if([hit isEqual:@"RS"]){if(!_look){_look=t;CGRect f=_rects[@"RS"].CGRectValue;_rightCenter=[[self rightMode] isEqual:@"fixed"]?CGPointMake(CGRectGetMidX(f),CGRectGetMidY(f)):p;[self updateRight:p];}}
    else if(hit){if(!_held[hit])_held[hit]=t;}
    else if(p.x<CGRectGetMidX(self.bounds)){if(!_left){_left=t;_center=p;_motion=CGPointZero;[self setNeedsDisplay];}}
    else if(!_look&&[[self rightMode] isEqual:@"swipe"]){_look=t;_lastPoint=p;}
    else if(!_look&&[[self rightMode] isEqual:@"floating"]){_look=t;_rightCenter=p;[self updateRight:p];}
  }
  [self syncKeys];[self setNeedsDisplay];
}
- (void)updateChoice:(CGPoint)p {
      CGFloat x=p.x-_start.x,y=p.y-_start.y;
      NSInteger i=fabs(x)>fabs(y)?(x>0?3:2):(y>0?1:0);
      _choice=hypot(x,y)>=_d*.33&&[_cfg[@"slots"][i][@"enabled"] boolValue]?i:-1;
}
- (void)updateRight:(CGPoint)p {
  CGFloat x=p.x-_rightCenter.x,y=p.y-_rightCenter.y,r=MAX(1.,_rects[@"RS"].CGRectValue.size.width*.32),m=hypot(x,y);
  CGFloat denominator=MAX(r,m);
  _rightMotion=CGPointMake(x/denominator,y/denominator);
  if(self.axis)self.axis(SDL_GAMEPAD_AXIS_RIGHTX,_rightMotion);
  CGFloat radius=_rects[@"RS"].CGRectValue.size.width*.5+2;
  [self setNeedsDisplayInRect:CGRectMake(_rightCenter.x-radius,_rightCenter.y-radius,radius*2,radius*2)];
}
- (void)touchesMoved:(NSSet<UITouch*>*)touches withEvent:(UIEvent*)event {
  for(UITouch *t in touches){
    CGPoint p=[t locationInView:self];
    if(t==_left){
      CGFloat x=p.x-_center.x,y=p.y-_center.y,r=MAX(1.,_rects[@"LS"].CGRectValue.size.width*.32),m=hypot(x,y);
      _motion=CGPointMake(x/MAX(m,r),y/MAX(m,r));
      BOOL previousSprint=_sprint;
      _sprint=[_spec[@"sprint"] boolValue]&&m>=r*(_sprint?.75:.90);
      if(self.axis)self.axis(SDL_GAMEPAD_AXIS_LEFTX,_motion);
      if(previousSprint!=_sprint)[self syncKeys];
      CGFloat radius=_rects[@"LS"].CGRectValue.size.width*.5+2;
      [self setNeedsDisplayInRect:CGRectMake(_center.x-radius,_center.y-radius,radius*2,radius*2)];
    }else if(t==_look){
      if(![[self rightMode] isEqual:@"swipe"]){[self updateRight:p];continue;}
      CGFloat k=[_cfg[@"sensitivity"] doubleValue]/MAX(1.,_d*.14);
      CGPoint v=CGPointMake(XTLimit((p.x-_lastPoint.x)*k,-1,1),XTLimit((p.y-_lastPoint.y)*k,-1,1));_lastPoint=p;
      if(self.axis)self.axis(SDL_GAMEPAD_AXIS_RIGHTX,v);
      if(_zero.isValid){
        _zero.fireDate=[NSDate dateWithTimeIntervalSinceNow:.062];
        continue;
      }
      __weak XTPanel *owner=self;
      _zero=[NSTimer timerWithTimeInterval:.062 repeats:NO block:^(NSTimer *timer){[owner zeroLook];}];
      [NSRunLoop.mainRunLoop addTimer:_zero forMode:NSRunLoopCommonModes];
    }else if(t==_dial){
      NSInteger oldChoice=_choice;
      [self updateChoice:p];
      if(_choice!=oldChoice)[self setNeedsDisplay];
    }
  }
}
- (void)finish:(NSSet<UITouch*>*)touches cancelled:(BOOL)cancel {
  for(UITouch *t in touches){
    if(t==_left){[self setNeedsDisplay];_sprint=NO;_left=nil;_motion=CGPointZero;if(self.axis)self.axis(SDL_GAMEPAD_AXIS_LEFTX,CGPointZero);}
    if(t==_look){_look=nil;_rightMotion=CGPointZero;[self zeroLook];[self setNeedsDisplay];}
    if(t==_dial){if(!cancel)[self updateChoice:[t locationInView:self]];[self setNeedsDisplay];_dial=nil;if(!cancel&&_choice>=0)[self selectIndex:_choice];_choice=-1;}
    for(NSString *k in _held.allKeys)if(_held[k]==t)[_held removeObjectForKey:k];
  }
  [self syncKeys];[self setNeedsDisplay];
}
- (void)touchesEnded:(NSSet<UITouch*>*)s withEvent:(UIEvent*)e {[self finish:s cancelled:NO];}
- (void)touchesCancelled:(NSSet<UITouch*>*)s withEvent:(UIEvent*)e {[self finish:s cancelled:YES];}
- (UIViewController*)presenter {
  UIViewController *vc=self.window.rootViewController;
  while(vc.presentedViewController)vc=vc.presentedViewController;
  return vc;
}
- (void)editIn:(UIView*)overlay {
  if(_editor)return;
  [self stopInput];
  WKWebViewConfiguration *settings=[WKWebViewConfiguration new];
  settings.websiteDataStore=WKWebsiteDataStore.nonPersistentDataStore;
  [settings.userContentController addScriptMessageHandler:self name:@"touch"];
  _editor=[[WKWebView alloc] initWithFrame:overlay.bounds configuration:settings];
  _editor.autoresizingMask=UIViewAutoresizingFlexibleWidth|UIViewAutoresizingFlexibleHeight;
  _editor.opaque=NO;_editor.backgroundColor=UIColor.clearColor;
  _editor.scrollView.contentInsetAdjustmentBehavior=UIScrollViewContentInsetAdjustmentNever;
  _editor.scrollView.scrollEnabled=NO;_editor.scrollView.backgroundColor=UIColor.clearColor;
  _editorReady=NO;
  _editor.navigationDelegate=self;
  _editor.alpha=.01;
  _editor.userInteractionEnabled=NO;
  [overlay addSubview:_editor];
  _exitEditor=[UIButton buttonWithType:UIButtonTypeSystem];
  _exitEditor.translatesAutoresizingMaskIntoConstraints=NO;
  [_exitEditor setTitle:@"×" forState:UIControlStateNormal];
  _exitEditor.accessibilityLabel=@"Close layout without saving";
  _exitEditor.titleLabel.font=[UIFont systemFontOfSize:26 weight:UIFontWeightSemibold];
  _exitEditor.backgroundColor=[UIColor colorWithWhite:.14 alpha:.94];
  _exitEditor.tintColor=UIColor.whiteColor;
  _exitEditor.layer.cornerRadius=22;
  [_exitEditor addTarget:self action:@selector(closeEditor) forControlEvents:UIControlEventTouchUpInside];
  [overlay addSubview:_exitEditor];
  [NSLayoutConstraint activateConstraints:@[
    [_exitEditor.leadingAnchor constraintEqualToAnchor:overlay.safeAreaLayoutGuide.leadingAnchor constant:6],
    [_exitEditor.topAnchor constraintEqualToAnchor:overlay.safeAreaLayoutGuide.topAnchor constant:1],
    [_exitEditor.widthAnchor constraintEqualToConstant:44],
    [_exitEditor.heightAnchor constraintEqualToConstant:44]
  ]];
  __weak XTPanel *owner=self;
  __weak WKWebView *loading=_editor;
  dispatch_after(dispatch_time(DISPATCH_TIME_NOW, 6*NSEC_PER_SEC),dispatch_get_main_queue(),^{
    XTPanel *panel=owner;
    if(panel && panel->_editor && panel->_editor==loading && !panel->_editorReady){
      NSLog(@"Studio Touch editor timed out");
      [panel closeEditor];
    }
  });
  self.hidden=YES;
  NSString *html=[NSString stringWithUTF8String:XTDocument];
  NSString *start=[NSString stringWithFormat:@"<script>window.studioInit={config:%@};",XTDecode(XTEncode(_cfg))];
  [_editor loadHTMLString:[html stringByReplacingOccurrencesOfString:@"<script>" withString:start] baseURL:nil];
}
- (void)closeEditor {
  [_exitEditor removeFromSuperview];_exitEditor=nil;
  _editorReady=NO;
  _editor.navigationDelegate=nil;
  [_editor stopLoading];
  [_editor.configuration.userContentController removeScriptMessageHandlerForName:@"touch"];
  [_editor removeFromSuperview];_editor=nil;self.hidden=NO;
}
- (void)webViewWebContentProcessDidTerminate:(WKWebView*)web {
  if(web==_editor)[self closeEditor];
}
- (void)webView:(WKWebView*)web didFailNavigation:(WKNavigation*)navigation withError:(NSError*)error {
  if(web==_editor)[self closeEditor];
}
- (void)webView:(WKWebView*)web didFailProvisionalNavigation:(WKNavigation*)navigation withError:(NSError*)error {
  if(web==_editor)[self closeEditor];
}
- (void)userContentController:(WKUserContentController*)c didReceiveScriptMessage:(WKScriptMessage*)msg {
  if(!msg.frameInfo.mainFrame||msg.webView!=_editor||![msg.body isKindOfClass:NSDictionary.class])return;
  NSDictionary *data=msg.body,*candidate=data[@"config"];NSString *kind=data[@"kind"];
  if([kind isEqual:@"ready"]){
    _editorReady=YES;_editor.alpha=1;_editor.userInteractionEnabled=YES;
    return;
  }
  if([kind isEqual:@"cancel"]){[self closeEditor];return;}
  if(![candidate isKindOfClass:NSDictionary.class]||![candidate[@"format"] isEqual:XTPreferences]||
     ![candidate[@"slots"] isKindOfClass:NSArray.class]||[candidate[@"slots"] count]!=4)return;
  if([kind isEqual:@"done"]){
    _cfg=[candidate mutableCopy];[self selectIndex:[_cfg[@"active"] integerValue]];[self closeEditor];return;
  }
  UIDocumentPickerViewController *picker=nil;
  if([kind isEqual:@"export"]){
    _exportURL=[[NSURL fileURLWithPath:NSTemporaryDirectory()] URLByAppendingPathComponent:@"Touch-layout.json"];
    NSData *json=[NSJSONSerialization dataWithJSONObject:candidate options:NSJSONWritingPrettyPrinted error:nil];
    if(![json writeToURL:_exportURL atomically:YES]){
      [_editor evaluateJavaScript:@"toast('Could not write the layout file.')" completionHandler:nil];return;
    }
    picker=[[UIDocumentPickerViewController alloc] initForExportingURLs:@[_exportURL] asCopy:YES];
  }else if([kind isEqual:@"import"]){
    picker=[[UIDocumentPickerViewController alloc] initForOpeningContentTypes:@[UTTypeJSON] asCopy:YES];
  }
  if(picker){picker.delegate=self;[[self presenter] presentViewController:picker animated:YES completion:nil];}
}
- (void)documentPickerWasCancelled:(UIDocumentPickerViewController*)picker {
  if(_exportURL)[NSFileManager.defaultManager removeItemAtURL:_exportURL error:nil];
  _exportURL=nil;
}
- (void)documentPicker:(UIDocumentPickerViewController*)picker didPickDocumentsAtURLs:(NSArray<NSURL*>*)urls {
  if(_exportURL){[self documentPickerWasCancelled:picker];return;}
  NSURL *url=urls.firstObject;if(!url.isFileURL)return;
  NSNumber *size=nil;[url getResourceValue:&size forKey:NSURLFileSizeKey error:nil];
  NSData *file=size&&size.unsignedLongLongValue<=65536?[NSData dataWithContentsOfURL:url]:nil;
  id value=file?[NSJSONSerialization JSONObjectWithData:file options:0 error:nil]:nil;
  NSString *js=@"toast('Invalid layout. Choose a JSON under 64 KB.')";
  if([value isKindOfClass:NSDictionary.class]){
    js=[NSString stringWithFormat:@"window.receiveLayout(%@)",XTDecode(XTEncode(value))];
  }
  [_editor evaluateJavaScript:js completionHandler:nil];
}
@end
